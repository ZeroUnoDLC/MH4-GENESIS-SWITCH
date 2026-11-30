// MH4 Genesis S7-05 (0063): candidates of repeated or cut sound in a WAV file. It reports CANDIDATES, never causes: what a
// candidate is, and what it cannot tell, is below. Built and run by tools/audio_repeats.sh (clang, no other dependency).
//
//   audio_repeats FILE.wav...     the candidates of each file (16-bit PCM, one or two channels)
//   audio_repeats --self-test     the synthetic signals with their recall and false positives; fails on a miss
//
// A "repeat" is a segment of 10 to 1000 ms (NEAR: 40 to 1000) followed at once by a copy of itself (or by up to kMaxCopies copies):
//   EXACT  sample for sample, in both channels. The sound of one output replayed at its output (a device's buffer played again)
//          gives this; other music never does, except sound that is itself an exact copy of its neighbour (a loop of a few
//          repetitions, a drum machine alone, a short tone whose period divides the segment).
//   NEAR   a copy that is not sample exact (similarity of at least kNear). It also needs to be much more alike than what is just
//          before and just after it at the same lag (kContrast): music is like itself at its own beat, and then the neighbours
//          are alike too. If the segment has a period of its own, that period must break at the join (a note that goes on keeps
//          it, a jump back does not, unless it is a whole number of periods). Under kMinNearMs (40 ms) near copies are not looked
//          for: one or two cycles of a bass note look like one. A copy of that kind can still show up with another, longer length.
//          It still flags music in which a passage plays exactly twice and changes, which a stutter cannot be told from.
// A repeat of one source of the mix under other sound that goes on is usually neither (too little of it is the same). Not reported:
// more than kMaxCopies copies (a steady loop), a near segment too smooth to tell (nothing in it changes), silence, and what
// reaches the file's ends (its surroundings are missing). The self-test's limits were set on synthetic signals; what it gives
// on real sound has to be measured on that sound.
//   GAP    silence of 3 to 1000 ms between loud sound, its start and its end both abrupt: an underrun, or a song that stops and
//          starts. A pause that fades out or in is not one.
//
// The times are of the repeat's COPY (where the sound repeats), or of the gap. For PREFIX_game.wav and PREFIX_out.wav of
// --audio-record, the sample position (second column) is the one PREFIX_index.txt is in.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

namespace {

constexpr double kMinLagMs = 10.0, kMaxLagMs = 1000.0;
constexpr double kMinNearMs = 40.0;     // a near copy is at least this long: one or two cycles of a bass note look like a copy
constexpr int kMaxCopies = 4;           // more copies in a row than this are a loop
constexpr double kNear = 0.97;          // similarity of a near copy: 1 - |a - b|^2 / (|a|^2 + |b|^2)
constexpr double kContrast = 0.45;      // how much more alike it has to be than both of its neighbours
constexpr double kPeriodic = 0.90;      // a segment this alike to itself at a shorter lag has that period
constexpr double kSilence = 200.0;      // below this RMS (about -44 dB of full scale) a segment is silence
constexpr double kMinGapMs = 3.0, kMaxGapMs = 1000.0;

struct Wav {
    int rate = 0;
    std::vector<int16_t> l, r;  // (one channel: both are it)
};

struct Candidate {
    enum Kind { Exact, Near, Gap } kind = Near;
    size_t start = 0;    // frame where the copy (or the gap) starts
    size_t lag = 0;      // the segment's length (or the gap's)
    double copies = 1;   // how many copies follow it
    double score = 0.0;  // similarity (repeats)
};

// ---- the detector ---------------------------------------------------------------------------------------------------------

// 1 - |a - b|^2 / (|a|^2 + |b|^2) of the `n` frames from `a` and from `b`, both channels: 1 for a copy, about 0 for sounds that
// have nothing to do with each other. Also the energy of both, to tell silence.
double Similarity(const Wav& w, size_t a, size_t b, size_t n, double* energy = nullptr) {
    double d = 0.0, e = 0.0;
    for (size_t i = 0; i < n; ++i) {
        const double al = w.l[a + i], bl = w.l[b + i], ar = w.r[a + i], br = w.r[b + i];
        d += (al - bl) * (al - bl) + (ar - br) * (ar - br);
        e += al * al + bl * bl + ar * ar + br * br;
    }
    if (energy != nullptr) *energy = e;
    return e > 0.0 ? 1.0 - d / e : 0.0;
}

double Rms(const Wav& w, size_t from, size_t to) {
    double e = 0.0;
    for (size_t i = from; i < to; ++i) e += double(w.l[i]) * w.l[i] + double(w.r[i]) * w.r[i];
    return to > from ? std::sqrt(e / (2.0 * double(to - from))) : 0.0;
}

bool SameFrame(const Wav& w, size_t a, size_t b) { return w.l[a] == w.l[b] && w.r[a] == w.r[b]; }

// The exact copies: each window of kWindow frames is looked up in a table of the last place with the same hash, which gives the
// shortest lag at which it repeats. A sound with a period under kMinLagMs is found at its period, so it is no candidate.
void FindExact(const Wav& w, std::vector<Candidate>* out) {
    constexpr size_t kWindow = 128;
    const size_t frames = w.l.size(), min_lag = size_t(kMinLagMs * w.rate / 1000.0), max_lag = size_t(kMaxLagMs * w.rate / 1000.0);
    if (frames < kWindow + min_lag) return;
    const auto value = [&](size_t i) { return uint64_t(uint16_t(w.l[i])) << 16 | uint16_t(w.r[i]); };
    constexpr uint64_t kBase = 0x9E3779B97F4A7C15ull | 1;
    uint64_t top = 1, hash = 0;
    double energy = 0.0;
    const auto square = [&](size_t i) { return double(w.l[i]) * w.l[i] + double(w.r[i]) * w.r[i]; };
    for (size_t i = 0; i < kWindow; ++i) {
        hash = hash * kBase + value(i) + 1;
        energy += square(i);
        if (i + 1 < kWindow) top *= kBase;
    }
    struct Entry {
        uint64_t hash = 0;
        size_t at = SIZE_MAX;
    };
    std::vector<Entry> table(size_t{1} << 22);
    size_t skip_to = 0;
    for (size_t n = 0; n + kWindow <= frames; ++n) {
        Entry& entry = table[hash >> 42];
        const bool known = entry.at != SIZE_MAX && entry.hash == hash;
        const size_t lag = known ? n - entry.at : 0;
        const bool loud = energy > kSilence * kSilence * 2.0 * double(kWindow);
        if (known && n >= skip_to && loud && lag >= min_lag && lag <= max_lag && SameFrame(w, n, n - lag) &&
            SameFrame(w, n + kWindow - 1, n - lag + kWindow - 1)) {
            size_t from = n, to = n;
            while (to < frames && SameFrame(w, to, to - lag)) ++to;
            while (from > lag && SameFrame(w, from - 1, from - 1 - lag)) --from;
            const size_t run = to - from;
            const double copies = double(run) / double(lag);
            if (copies >= 0.9 && copies < kMaxCopies + 0.5 && from > lag && to < frames && Rms(w, from - lag, from) >= kSilence) {
                out->push_back({Candidate::Exact, from, lag, copies, 1.0});
            }
            if (run >= kWindow) skip_to = to - kWindow + 1;
        }
        entry = {hash, n};
        if (n + kWindow < frames) {
            hash = (hash - (value(n) + 1) * top) * kBase + value(n + kWindow) + 1;
            energy += square(n + kWindow) - square(n);
        }
    }
}

// One channel at about 4 kHz, without its lowest frequencies: what the near copies are looked for in.
std::vector<float> Coarse(const Wav& w, size_t factor) {
    const size_t frames = w.l.size();
    std::vector<float> a(frames), b(frames);
    double previous = 0.0, high = 0.0;
    const double keep = std::exp(-2.0 * 3.14159265358979 * 40.0 / w.rate);  // a 40 Hz high-pass
    for (size_t i = 0; i < frames; ++i) {
        const double v = 0.5 * (double(w.l[i]) + w.r[i]);
        high = keep * (high + v - previous);
        previous = v;
        a[i] = float(high);
    }
    for (int pass = 0; pass < 2; ++pass) {  // two moving averages of `factor` frames
        double sum = 0.0;
        for (size_t i = 0; i < frames; ++i) {
            sum += a[i];
            if (i >= factor) sum -= a[i - factor];
            b[i] = float(sum / double(factor));
        }
        std::swap(a, b);
    }
    std::vector<float> out(frames / factor);
    for (size_t i = 0; i < out.size(); ++i) out[i] = a[i * factor];
    return out;
}

// Whether the copy of the segment is only its sound going on: the segment has a period (2 ms to half its length, after a shorter
// lag at which it is unlike itself), and the period also holds over the join of the segment and its copy. A sound that jumps back,
// as a stutter makes it do, breaks its period there (unless the jump is a whole number of periods, which cannot be heard either).
bool GoesOn(const std::vector<float>& x, double rate, size_t from, size_t length) {
    const auto alike = [&](size_t a, size_t b, size_t count) {
        double d = 0.0, e = 0.0;
        for (size_t i = 0; i < count; ++i) {
            d += double(x[a + i] - x[b + i]) * double(x[a + i] - x[b + i]);
            e += double(x[a + i]) * x[a + i] + double(x[b + i]) * x[b + i];
        }
        return e > 0.0 ? 1.0 - d / e : 1.0;
    };
    bool unlike = false;
    size_t period = 0;
    double best = kPeriodic;
    for (size_t lag = std::max<size_t>(2, size_t(0.002 * rate)); lag * 2 <= length; ++lag) {
        const double s = alike(from, from + lag, length - lag);
        if (s < 0.5) unlike = true;
        else if (unlike && s >= best) best = s, period = lag;
    }
    if (!unlike) return true;  // (nothing in it changes: too smooth to tell a copy)
    return period != 0 && alike(from + length - period, from + length, period) >= best - 0.1;
}

// The near copies. Every lag is looked at in the coarse signal, in parallel; what stands out from its neighbours is then looked at
// in the whole one.
void FindNear(const Wav& w, std::vector<Candidate>* out) {
    const size_t factor = std::max<size_t>(1, size_t(std::lround(w.rate / 4000.0)));
    const double rate = double(w.rate) / double(factor);
    const std::vector<float> x = Coarse(w, factor);
    const size_t n = x.size(), min_lag = size_t(kMinNearMs * rate / 1000.0), max_lag = size_t(kMaxLagMs * rate / 1000.0);
    if (n < 4 * min_lag) return;
    std::vector<double> energy(n + 1, 0.0);
    for (size_t i = 0; i < n; ++i) energy[i + 1] = energy[i] + double(x[i]) * x[i];

    struct Hit {
        size_t at = 0, lag = 0;  // the segment's start and the lag, coarse
        double s = 0.0;
    };
    std::vector<Hit> hits;
    std::atomic<size_t> next{min_lag};
    const unsigned workers = std::max(1u, std::thread::hardware_concurrency());
    std::vector<std::vector<Hit>> per_worker(workers);
    const auto work = [&](std::vector<Hit>* mine) {
        std::vector<double> cross;
        for (size_t lag; (lag = next.fetch_add(1)) <= max_lag && 4 * lag <= n;) {
            cross.assign(n - lag + 1, 0.0);
            for (size_t i = 0; i + lag < n; ++i) cross[i + 1] = cross[i] + double(x[i]) * x[i + lag];
            const size_t last = n - 2 * lag;  // the last segment start whose copy is whole
            const double quiet = kSilence * kSilence * double(2 * lag) * 0.25;
            const auto similarity = [&](size_t p) {
                const double e = energy[p + 2 * lag] - energy[p];
                return e > quiet ? 2.0 * (cross[p + lag] - cross[p]) / e : 0.0;
            };
            const size_t step = std::max<size_t>(1, lag / 32);
            for (size_t p = lag; p + lag <= last; p += step) {
                if (similarity(p) < 0.85) continue;
                size_t end = p, best = p;
                double top = 0.0;
                for (; end <= last && similarity(end) >= 0.85; end += step) {
                    if (similarity(end) > top) top = similarity(end), best = end;
                }
                const size_t before = p - lag, after = end + lag;
                if (end - p < size_t(kMaxCopies) * lag && after <= last && top > 0.93 &&
                    top - std::max(similarity(before), similarity(after)) >= 0.8 * kContrast) {
                    mine->push_back({best, lag, top});
                }
                p = end;
            }
        }
    };
    std::vector<std::thread> threads;
    for (unsigned i = 0; i < workers; ++i) threads.emplace_back(work, &per_worker[i]);
    for (std::thread& thread : threads) thread.join();
    for (const std::vector<Hit>& mine : per_worker) hits.insert(hits.end(), mine.begin(), mine.end());

    // the neighbouring lags and places of one copy all stand out: the best of each group goes on
    std::sort(hits.begin(), hits.end(), [](const Hit& a, const Hit& b) {
        return a.s != b.s ? a.s > b.s : a.lag != b.lag ? a.lag < b.lag : a.at < b.at;
    });
    std::vector<Hit> kept;
    for (const Hit& h : hits) {
        const bool same = std::any_of(kept.begin(), kept.end(), [&](const Hit& k) {
            return std::max(k.lag, h.lag) - std::min(k.lag, h.lag) <= 2 + h.lag / 100 && std::max(k.at, h.at) - std::min(k.at, h.at) <= h.lag;
        });
        if (!same) kept.push_back(h);
        if (kept.size() >= 4000) break;
    }
    const size_t frames = w.l.size(), block = std::max<size_t>(1, size_t(w.rate) / 1000);
    for (const Hit& h : kept) {
        // the lag to the frame
        const size_t at = h.at * factor;
        size_t lag = 0;
        double best = 0.0;
        for (size_t l = (h.lag - 1) * factor; l <= (h.lag + 1) * factor; ++l) {
            if (at + 2 * l > frames) break;
            const double s = Similarity(w, at, at + l, l);
            if (s > best) best = s, lag = l;
        }
        if (lag == 0) continue;
        // how far the copy goes at that lag, in blocks of 1 ms (two unlike ones in a row end it)
        const auto alike = [&](size_t p) {  // frames p.. against p + lag..
            return p + lag + block <= frames && Similarity(w, p, p + lag, block) >= 0.8;
        };
        const size_t middle = at + lag / 2;
        size_t from = middle, to = middle;
        for (size_t bad = 0, p = middle; bad < 2 && p + lag + block <= frames; p += block) {
            if (alike(p)) bad = 0, to = p + block;
            else ++bad;
        }
        for (size_t bad = 0, p = middle; bad < 2 && p >= block; p -= block) {
            if (alike(p - block)) bad = 0, from = p - block;
            else ++bad;
        }
        const double copies = double(to - from) / double(lag);
        if (copies < 0.9 || copies >= kMaxCopies + 0.5 || from < lag || to + 2 * lag > frames || from + 2 * lag > frames) continue;
        double power = 0.0;
        const double s = Similarity(w, from, from + lag, lag, &power);
        if (s < kNear || std::sqrt(power / (4.0 * double(lag))) < kSilence) continue;
        const double before = Similarity(w, from - lag, from, lag), after = Similarity(w, to, to + lag, lag);
        if (s - std::max(before, after) < kContrast) continue;
        const size_t coarse_from = size_t(std::lround(double(from) / double(factor)));
        const size_t coarse_lag = size_t(std::lround(double(lag) / double(factor)));
        if (coarse_from + coarse_lag + coarse_lag / 2 > n || GoesOn(x, rate, coarse_from, coarse_lag)) continue;
        out->push_back({Candidate::Near, from + lag, lag, copies, s});
    }
}

// Silence (no sample above kZero) between loud sound, with no fade: the level right before it and right after it is near that of
// the 25 ms around them. The last 2.5 ms before it do not count: the stream's own rule fades over 2 ms when it runs dry.
void FindGaps(const Wav& w, std::vector<Candidate>* out) {
    constexpr int kZero = 8;
    const size_t frames = w.l.size();
    const auto ms = [&](double v) { return size_t(v * w.rate / 1000.0); };
    const auto zero = [&](size_t i) { return std::abs(int(w.l[i])) <= kZero && std::abs(int(w.r[i])) <= kZero; };
    for (size_t i = 0; i < frames;) {
        if (!zero(i)) {
            ++i;
            continue;
        }
        size_t end = i;
        while (end < frames && zero(end)) ++end;
        const size_t length = end - i;
        if (length >= ms(kMinGapMs) && length <= ms(kMaxGapMs) && i >= ms(30.0) && end + ms(30.0) <= frames) {
            const double before = Rms(w, i - ms(7.5), i - ms(2.5)), around_before = Rms(w, i - ms(30.0), i - ms(7.5));
            const double after = Rms(w, end, end + ms(5.0)), around_after = Rms(w, end + ms(5.0), end + ms(30.0));
            if (before >= 2.0 * kSilence && after >= 2.0 * kSilence && before >= 0.25 * around_before && after >= 0.25 * around_after) {
                out->push_back({Candidate::Gap, i, length, 0.0, 0.0});
            }
        }
        i = end;
    }
}

std::vector<Candidate> Detect(const Wav& wav) {
    std::vector<Candidate> found;
    FindExact(wav, &found);
    FindNear(wav, &found);
    // one place, one candidate: the exact ones first, then the most alike and the shortest
    std::stable_sort(found.begin(), found.end(), [](const Candidate& a, const Candidate& b) {
        if (a.kind != b.kind) return a.kind < b.kind;
        return a.score != b.score ? a.score > b.score : a.lag < b.lag;
    });
    std::vector<Candidate> out;
    for (const Candidate& c : found) {
        const auto first = [](const Candidate& k) { return k.start - k.lag; };
        const auto last = [](const Candidate& k) { return k.start + size_t(k.copies * double(k.lag)); };
        const bool covered = std::any_of(out.begin(), out.end(), [&](const Candidate& k) {
            const size_t from = std::max(first(c), first(k)), to = std::min(last(c), last(k));
            return to > from && 2 * (to - from) > std::min(last(c) - first(c), last(k) - first(k));
        });
        if (!covered) out.push_back(c);
    }
    FindGaps(wav, &out);
    std::sort(out.begin(), out.end(), [](const Candidate& a, const Candidate& b) { return a.start < b.start; });
    return out;
}

bool Load(const char* path, Wav* wav, std::string* error) {
    std::FILE* file = std::fopen(path, "rb");
    if (file == nullptr) {
        *error = "cannot open it";
        return false;
    }
    const auto u32 = [](const uint8_t* p) { return uint32_t(p[0]) | uint32_t(p[1]) << 8 | uint32_t(p[2]) << 16 | uint32_t(p[3]) << 24; };
    uint8_t head[12];
    bool ok = std::fread(head, 1, 12, file) == 12 && std::memcmp(head, "RIFF", 4) == 0 && std::memcmp(head + 8, "WAVE", 4) == 0;
    int channels = 0, bits = 0, format = 0;
    std::vector<int16_t> data;
    while (ok) {
        uint8_t chunk[8];
        if (std::fread(chunk, 1, 8, file) != 8) break;
        const uint32_t size = u32(chunk + 4);
        if (std::memcmp(chunk, "fmt ", 4) == 0 && size >= 16) {
            std::vector<uint8_t> fmt(size);
            ok = std::fread(fmt.data(), 1, size, file) == size;
            format = fmt[0] | fmt[1] << 8, channels = fmt[2] | fmt[3] << 8;
            wav->rate = int(u32(&fmt[4])), bits = fmt[14] | fmt[15] << 8;
            if (size & 1) std::fseek(file, 1, SEEK_CUR);
        } else if (std::memcmp(chunk, "data", 4) == 0) {
            data.resize(size / 2);
            const size_t got = std::fread(data.data(), 2, data.size(), file);  // (a file cut short keeps what is there)
            data.resize(got);
            break;
        } else if (std::fseek(file, long(size + (size & 1)), SEEK_CUR) != 0) {
            break;
        }
    }
    std::fclose(file);
    if (!ok || format != 1 || bits != 16 || (channels != 1 && channels != 2) || wav->rate <= 0) {
        *error = "not a 16-bit PCM WAV file of one or two channels";
        return false;
    }
    const size_t frames = data.size() / size_t(channels);
    wav->l.resize(frames), wav->r.resize(frames);
    for (size_t i = 0; i < frames; ++i) {
        wav->l[i] = data[i * size_t(channels)];
        wav->r[i] = data[i * size_t(channels) + size_t(channels) - 1];
    }
    return true;
}

// ---- the self-test --------------------------------------------------------------------------------------------------------

constexpr int kTestRate = 32728;
constexpr double kPi = 3.14159265358979323846;
constexpr double kNearFloor = 0.85;  // the part of the near repeats the self-test asks for

struct Random {
    uint64_t state;
    double Next() {  // 0 to 1
        state = state * 6364136223846793005ull + 1442695040888963407ull;
        return double(state >> 11) / double(1ull << 53);
    }
    double Signed() { return Next() * 2.0 - 1.0; }
};

using Signal = std::vector<float>;  // mono, full scale 1

// Something like music: a melody (notes of random length and pitch, two harmonics, a decay), a bass line, and noise hits. Nothing
// in it repeats on purpose, and its notes come at irregular times.
Signal Music(uint64_t seed, double seconds) {
    Random random{seed};
    Signal out(size_t(seconds * kTestRate), 0.0f);
    const auto note = [&](size_t at, double hz, double length, double level, double decay) {
        const size_t n = size_t(length * kTestRate);
        const double phase = random.Next() * 2.0 * kPi;
        for (size_t i = 0; i < n && at + i < out.size(); ++i) {
            const double t = double(i) / kTestRate;
            const double env = std::min(1.0, t / 0.005) * std::exp(-t * decay) * std::min(1.0, (length - t) / 0.01);
            out[at + i] += float(level * env * (std::sin(2 * kPi * hz * t + phase) + 0.4 * std::sin(4.02 * kPi * hz * t) +
                                                0.2 * std::sin(6.05 * kPi * hz * t)));
        }
    };
    for (double t = 0.0; t < seconds;) {
        const double length = 0.08 + random.Next() * 0.5;
        note(size_t(t * kTestRate), 220.0 * std::pow(2.0, std::floor(random.Next() * 24.0) / 12.0), length * 1.3, 0.18, 4.0);
        t += length;
    }
    for (double t = 0.0; t < seconds;) {
        const double length = 0.25 + random.Next() * 0.6;
        note(size_t(t * kTestRate), 55.0 * std::pow(2.0, std::floor(random.Next() * 12.0) / 12.0), length, 0.2, 2.0);
        t += length;
    }
    for (double t = 0.1; t < seconds; t += 0.1 + random.Next() * 0.4) {  // noise hits
        const size_t at = size_t(t * kTestRate), n = size_t(0.06 * kTestRate);
        for (size_t i = 0; i < n && at + i < out.size(); ++i) {
            out[at + i] += float(0.15 * random.Signed() * std::exp(-double(i) / (0.012 * kTestRate)));
        }
    }
    for (float& v : out) v += float(0.004 * random.Signed());  // the mix's own noise
    return out;
}

// A pattern of `beat` seconds (a kick, a bass note and two noise hits), the same samples again and again.
Signal Loop(double beat, double seconds, bool variation) {
    const size_t n = size_t(beat * kTestRate);
    Random random{99};
    Signal pattern(n, 0.0f);
    for (size_t i = 0; i < n; ++i) {
        const double t = double(i) / kTestRate;
        pattern[i] += float(0.4 * std::exp(-t * 18.0) * std::sin(2 * kPi * (50.0 + 80.0 * std::exp(-t * 30.0)) * t));
        pattern[i] += float(0.15 * std::sin(2 * kPi * 110.0 * t) * std::exp(-t * 3.0));
        for (const double hit : {beat * 0.5, beat * 0.75}) {
            if (t >= hit) pattern[i] += float(0.2 * random.Signed() * std::exp(-(t - hit) * 60.0));
        }
    }
    Signal out;
    Random jitter{5};
    while (out.size() < size_t(seconds * kTestRate)) {
        const float gain = variation ? float(0.8 + 0.2 * jitter.Next()) : 1.0f;
        for (const float v : pattern) out.push_back(v * gain + (variation ? float(0.01 * jitter.Signed()) : 0.0f));
    }
    out.resize(size_t(seconds * kTestRate));
    return out;
}

Signal Sines(const std::vector<double>& hz, double seconds, double level) {
    Signal out(size_t(seconds * kTestRate), 0.0f);
    for (size_t i = 0; i < out.size(); ++i) {
        for (const double f : hz) out[i] += float(level * std::sin(2 * kPi * f * double(i) / kTestRate));
    }
    return out;
}

Signal Noise(double seconds, double level, bool dark) {
    Random random{77};
    Signal out(size_t(seconds * kTestRate), 0.0f);
    double low = 0.0;
    for (float& v : out) {
        const double white = random.Signed();
        low += 0.05 * (white - low);
        v = float(level * (dark ? low * 6.0 : white));
    }
    return out;
}

Wav ToWav(const Signal& in) {  // two channels, the right one quieter and delayed: both must match
    Wav wav;
    wav.rate = kTestRate;
    wav.l.resize(in.size()), wav.r.resize(in.size());
    for (size_t i = 0; i < in.size(); ++i) {
        wav.l[i] = int16_t(std::lround(std::clamp(double(in[i]), -1.0, 1.0) * 32000.0));
        wav.r[i] = int16_t(std::lround(std::clamp(double(in[i >= 7 ? i - 7 : 0]), -1.0, 1.0) * 22000.0));
    }
    return wav;
}

struct Planted {
    double at_ms;      // where the copy (or the gap) starts in the result
    double length_ms;  // the segment's (or the gap's)
    int copies;        // 0: a gap
};

// The signal with `copies` copies of the `length_ms` before each `at_ms` put in there (an out-of-phase jump, as a stutter makes),
// and the gaps zeroed. `extra` is the level of noise added to the copies only (0: they stay exact). The positions must ascend.
Signal Plant(const Signal& in, const std::vector<std::pair<double, double>>& spots, int copies, double extra, uint64_t seed,
             std::vector<Planted>* planted) {
    Random random{seed};
    Signal out;
    size_t from = 0;
    for (const auto& [at, length] : spots) {
        const size_t pos = size_t(at * kTestRate / 1000.0), n = size_t(length * kTestRate / 1000.0);
        out.insert(out.end(), in.begin() + std::ptrdiff_t(from), in.begin() + std::ptrdiff_t(pos));
        from = pos;
        if (copies == 0) {
            planted->push_back({double(out.size()) * 1000.0 / kTestRate, length, 0});
            out.insert(out.end(), n, 0.0f);
            from = pos + n;
            continue;
        }
        planted->push_back({double(out.size()) * 1000.0 / kTestRate, length, copies});
        const Signal segment(out.end() - std::ptrdiff_t(n), out.end());
        for (int c = 0; c < copies; ++c) {
            for (const float v : segment) out.push_back(v + float(extra * random.Signed()));
        }
    }
    out.insert(out.end(), in.begin() + std::ptrdiff_t(from), in.end());
    return out;
}

std::string Describe(const Candidate& c, int rate) {
    char text[200];
    const double s = double(c.start) / rate, ms = double(c.lag) * 1000.0 / rate;
    if (c.kind == Candidate::Gap) {
        std::snprintf(text, sizeof text, "%9.3f s  %10zu  GAP    %7.1f ms", s, c.start, ms);
    } else {
        std::snprintf(text, sizeof text, "%9.3f s  %10zu  %s %7.1f ms repeated x%.1f  similarity %.4f", s, c.start,
                      c.kind == Candidate::Exact ? "EXACT " : "NEAR  ", ms, c.copies, c.score);
    }
    return text;
}

bool Matches(const Candidate& c, const Planted& p, int rate) {
    const double at = double(c.start) * 1000.0 / rate, length = double(c.lag) * 1000.0 / rate;
    if ((c.kind == Candidate::Gap) != (p.copies == 0)) return false;
    return std::abs(at - p.at_ms) <= std::max(2.0, 0.1 * p.length_ms) && std::abs(length - p.length_ms) <= std::max(1.0, 0.05 * p.length_ms);
}

enum class Row { Strong, Near, Unlooked };  // what the self-test asks of the planted ones: all of them, most of them, nothing

int SelfTest() {
    struct Totals {
        size_t planted = 0, found = 0;
    } strong, near_class;
    size_t false_total = 0, misses = 0, other_length = 0;
    std::printf("%-58s %8s %8s  %s\n", "signal", "planted", "found", "other candidates (at a planted place / elsewhere)");
    // An exact repeat or a gap (Strong) has to be found and a near one most of the time (kNearFloor). A candidate where something was
    // planted but of another length is counted apart (there is a stutter there); anywhere else it is a false positive.
    const auto run = [&](const char* name, const Signal& signal, const std::vector<Planted>& planted, Row row) {
        const Wav wav = ToWav(signal);
        const std::vector<Candidate> candidates = Detect(wav);
        std::vector<bool> used(candidates.size(), false);
        size_t found = 0;
        for (const Planted& p : planted) {
            bool hit = false;
            for (size_t i = 0; i < candidates.size() && !hit; ++i) {
                if (!used[i] && Matches(candidates[i], p, wav.rate)) hit = used[i] = true;
            }
            if (hit) ++found;
            else if (row != Row::Unlooked) std::printf("   MISSED: %s of %.1f ms at %.3f s\n", p.copies == 0 ? "gap" : "repeat", p.length_ms, p.at_ms / 1000.0);
        }
        size_t at_planted = 0, elsewhere = 0;
        for (size_t i = 0; i < candidates.size(); ++i) {
            if (used[i]) continue;
            const double from = double(candidates[i].start - std::min(candidates[i].start, candidates[i].lag)) * 1000.0 / wav.rate;
            const double to = double(candidates[i].start) * 1000.0 / wav.rate + candidates[i].copies * double(candidates[i].lag) * 1000.0 / wav.rate;
            const bool planted_here = std::any_of(planted.begin(), planted.end(), [&](const Planted& p) {
                return p.copies != 0 && p.at_ms >= from && p.at_ms <= to;  // (the join is inside it)
            });
            ++(planted_here ? at_planted : elsewhere);
            std::printf("   %s: %s\n", planted_here ? "OTHER LENGTH" : "FALSE", Describe(candidates[i], wav.rate).c_str());
        }
        std::printf("%-58s %8zu %8zu  %zu / %zu\n", name, planted.size(), found, at_planted, elsewhere);
        if (row != Row::Unlooked) {
            Totals& totals = row == Row::Strong ? strong : near_class;
            totals.planted += planted.size(), totals.found += found;
        }
        false_total += elsewhere, other_length += at_planted;
        if (row == Row::Strong) misses += planted.size() - found;
    };

    // repeats: every length from 10 to 1000 ms, one copy and several, exact and near (some signals, so that no one seed decides)
    const std::vector<std::pair<double, double>> lengths = {{2000, 10},  {4000, 15},   {6000, 25},   {8000, 40},   {10000, 64}, {12000, 100},
                                                            {15000, 170}, {18000, 250}, {21000, 400}, {25000, 700}, {30000, 1000}};
    const std::vector<std::pair<double, double>> shorter = {{2000, 20}, {4000, 50}, {6000, 110}, {9000, 230}, {12000, 450}};
    const std::vector<std::pair<double, double>> near_one(lengths.begin() + 3, lengths.end());
    const std::vector<std::pair<double, double>> near_two(shorter.begin() + 1, shorter.end());
    const std::vector<std::pair<double, double>> too_short = {{2000, 12}, {4000, 18}, {6000, 25}, {8000, 33}};
    std::vector<Planted> planted;
    for (const uint64_t seed : {1, 11, 21, 31, 41}) {
        planted.clear();
        run("music, exact repeats of 10 to 1000 ms, one copy", Plant(Music(seed, 36.0), lengths, 1, 0.0, seed, &planted), planted, Row::Strong);
        planted.clear();
        run("music, exact repeats, three copies", Plant(Music(seed + 1, 18.0), shorter, 3, 0.0, seed, &planted), planted, Row::Strong);
        planted.clear();
        run("music, near repeats of 40 ms or more, one copy", Plant(Music(seed + 2, 36.0), near_one, 1, 0.005, seed, &planted), planted, Row::Near);
        planted.clear();
        run("music, near repeats of 50 ms or more, two copies", Plant(Music(seed + 3, 18.0), near_two, 2, 0.005, seed, &planted), planted, Row::Near);
        // near copies under kMinNearMs are not looked for (a bass note looks like one)
        planted.clear();
        const Signal hidden = Plant(Music(seed + 4, 12.0), too_short, 1, 0.005, seed, &planted);
        run("music, near repeats under 40 ms (not looked for)", hidden, planted, Row::Unlooked);
        planted.clear();
        run("music, gaps", Plant(Music(seed + 5, 14.0), {{2000, 5}, {4000, 20}, {6500, 60}, {9000, 200}}, 0, 0.0, seed, &planted), planted, Row::Strong);
        run("music, 60 s, nothing planted", Music(seed + 6, 60.0), {}, Row::Strong);
    }
    planted.clear();
    run("white noise, exact repeats", Plant(Noise(18.0, 0.2, false), shorter, 1, 0.0, 7, &planted), planted, Row::Strong);
    planted.clear();
    run("a drum loop with variation, exact repeats in it",
        Plant(Loop(0.5, 20.0, true), {{3100, 30}, {7300, 70}, {11700, 160}}, 1, 0.0, 8, &planted), planted, Row::Strong);

    // none of these has a candidate
    run("a 440 Hz sine", Sines({440.0}, 12.0, 0.4), {}, Row::Strong);
    run("a sine whose period is 32 samples", Sines({kTestRate / 32.0}, 12.0, 0.4), {}, Row::Strong);
    run("a 60 Hz sine (its period is over 10 ms)", Sines({60.0}, 12.0, 0.4), {}, Row::Strong);
    run("a chord", Sines({220.0, 277.18, 329.63}, 12.0, 0.2), {}, Row::Strong);
    run("a steady loop of 0.5 s, the same samples", Loop(0.5, 24.0, false), {}, Row::Strong);
    run("a steady loop of 0.35 s, the same samples", Loop(0.35, 24.0, false), {}, Row::Strong);
    run("a steady loop of 0.5 s with variation", Loop(0.5, 24.0, true), {}, Row::Strong);
    run("white noise", Noise(12.0, 0.2, false), {}, Row::Strong);
    run("dark noise", Noise(12.0, 0.2, true), {}, Row::Strong);
    run("silence", Signal(size_t(8.0 * kTestRate), 0.0f), {}, Row::Strong);
    {
        Signal steps = Music(6, 20.0);  // the level changes at once, and drops and comes back
        for (size_t i = 0; i < steps.size(); ++i) {
            const double t = double(i) / kTestRate;
            steps[i] *= t < 5.0 ? 0.4f : t < 10.0 ? 1.0f : t < 12.0 ? 0.15f : 0.8f;
        }
        run("music whose level changes", steps, {}, Row::Strong);
        Signal fades = Music(7, 20.0);  // pauses that fade out and in
        for (size_t i = 0; i < fades.size(); ++i) {
            const double t = std::fmod(double(i) / kTestRate, 5.0);
            fades[i] *= float(t < 4.0 ? 1.0 : t < 4.2 ? (4.2 - t) / 0.2 : t < 4.6 ? 0.0 : t < 4.8 ? (t - 4.6) / 0.2 : 1.0);
        }
        run("music with pauses that fade", fades, {}, Row::Strong);
    }
    const double near_recall = near_class.planted != 0 ? double(near_class.found) / double(near_class.planted) : 1.0;
    std::printf("exact repeats and gaps: %zu of %zu found; near repeats: %zu of %zu (%.0f %%); false positives: %zu; at a planted place "
                "but of another length: %zu\n", strong.found,
                strong.planted, near_class.found, near_class.planted, 100.0 * near_recall, false_total, other_length);
    const bool pass = misses == 0 && near_recall >= kNearFloor && false_total == 0;
    std::printf("self-test: %s (exact repeats and gaps must all be found, near ones at %.0f %% or more, and nothing else)\n",
                pass ? "PASS" : "FAIL", 100.0 * kNearFloor);
    return pass ? 0 : 1;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc == 2 && std::strcmp(argv[1], "--self-test") == 0) {
        return SelfTest();
    }
    if (argc < 2) {
        std::fprintf(stderr, "usage: audio_repeats FILE.wav... | --self-test\n");
        return 2;
    }
    int status = 0;
    for (int i = 1; i < argc; ++i) {
        Wav wav;
        std::string error;
        if (!Load(argv[i], &wav, &error)) {
            std::fprintf(stderr, "%s: %s\n", argv[i], error.c_str());
            status = 1;
            continue;
        }
        const std::vector<Candidate> candidates = Detect(wav);
        size_t counts[3] = {};
        for (const Candidate& c : candidates) ++counts[c.kind];
        const double seconds = double(wav.l.size()) / wav.rate;
        std::printf("%s: %.1f s at %d Hz; candidates (not causes): %zu exact repeats, %zu near repeats, %zu gaps\n", argv[i], seconds, wav.rate,
                    counts[Candidate::Exact], counts[Candidate::Near], counts[Candidate::Gap]);
        for (const Candidate& c : candidates) std::printf("%s\n", Describe(c, wav.rate).c_str());
    }
    return status;
}
