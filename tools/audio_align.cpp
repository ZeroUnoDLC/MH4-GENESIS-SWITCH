// MH4 Genesis S7-05 (0063): where one recording of a sound departs from another recording of the same sound. Built and run by
// tools/audio_align.sh (clang, no other dependency).
//
//   audio_align REF.wav TEST.wav     the places where TEST stops being REF at the expected place (16-bit PCM, one or two
//                                    channels, the same rate)
//   audio_align --self-test          the synthetic cases; fails on a planted event it misses and on any event too many
//
// For --audio-record: REF = PREFIX_game.wav (what the DSP handed to the stream) and TEST = PREFIX_out.wav (what the stream handed
// to the device side, before the resampler). With no fault of the stream, TEST is REF, late by the device's start, with silence
// put in at each underrun (and a fade around it) and frames left out after an overflow. Anything else was added by the stream.
// It also compares two runs' PREFIX_game.wav (the PC's and the console's), which only says something when the game's sound is the
// same in both, sample for sample: the first lines say whether it is.
//
// How. The two are compared sample for sample (both channels, exactly) from their first common sound on. At the first frame that
// differs, it looks ahead in TEST, frame by frame, for the next kBlock frames that are not silence and are somewhere in REF, equal
// there for kConfirm frames; of the places in REF, the nearest to where REF was. The stretch of TEST before that place is one
// event, of one of these kinds:
//   REPEAT   REF went back: TEST plays again what it had played (STEP says how far back)
//   SKIP     REF went ahead with nothing in TEST in between: frames of REF that TEST never plays (an overflow's discard)
//   SILENCE  quiet on both sides (|sample| <= kLoud in what TEST played and in what REF passed over or went back over): only the
//            timing of a quiet stretch changed (an underrun's silence with no fade, or one in a load)
//   CHANGED  TEST put in or replaced sound that is not at that place of REF: a fade, another mix, other sound, or silence in
//            place of REF's sound
// NET is the stretch's TEST frames minus STEP: the time it added (positive) or took away (negative).
// Limits. Silence matches silence at any distance, so where both are silent nothing is seen: silence put into a silence is
// reported where the sound comes back. Sound that is exactly periodic over kConfirm frames can resync a whole period away. A
// resync looks at most kMaxSearchS ahead in TEST and kMaxJumpS around REF; past that the comparison stops and says where. It
// compares what was recorded: what happens after PREFIX_out.wav (the resampler to 48 kHz, the device) is in neither file.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iterator>
#include <string>
#include <utility>
#include <vector>

namespace {

constexpr size_t kBlock = 32;           // frames hashed to find a place in REF (about 1 ms at 32,728 Hz)
constexpr size_t kConfirm = 512;        // frames that must be equal from that place on (about 16 ms)
constexpr int kLoud = 64;               // samples that all stay within this are quiet: such a block is never used to resync
constexpr double kMaxSearchS = 10.0;    // how far ahead in TEST a resync is looked for
constexpr double kMaxJumpS = 60.0;      // how far back or ahead of where it was REF may resync
constexpr size_t kMaxCandidates = 256;  // places of REF tried for one block of TEST, the nearest first
constexpr size_t kMaxPrinted = 500;     // events printed for one pair (all are counted)

struct Wav {
    int rate = 0;
    std::vector<int16_t> l, r;  // (one channel: both are it)
    size_t Frames() const { return l.size(); }
};

struct Event {
    enum Kind { Repeat, Skip, Silence, Changed } kind = Changed;
    size_t test = 0;      // where in TEST the stretch starts
    size_t test_len = 0;  // its frames in TEST
    size_t ref = 0;       // where REF was then
    long long step = 0;   // how far REF moved over the stretch (negative: back)
    int peak = 0;         // the largest |sample| of TEST in the stretch
    long long Net() const { return static_cast<long long>(test_len) - step; }
};

struct Result {
    bool synced = false;
    size_t test_start = 0, ref_start = 0;  // the first common sound
    std::vector<Event> events;
    size_t matched = 0;                    // TEST frames equal to REF at the expected place
    size_t test_end = 0, ref_end = 0;      // where the comparison stopped
    std::string end;                       // and why
};

const char* KindName(Event::Kind kind) {
    switch (kind) {
        case Event::Repeat: return "REPEAT";
        case Event::Skip: return "SKIP";
        case Event::Silence: return "SILENCE";
        case Event::Changed: return "CHANGED";
    }
    return "?";
}

// ---- the comparison -------------------------------------------------------------------------------------------------------

bool Equal(const Wav& a, size_t i, const Wav& b, size_t j) { return a.l[i] == b.l[j] && a.r[i] == b.r[j]; }

int Peak(const Wav& w, size_t from, size_t n) {
    int peak = 0;
    for (size_t i = from; i < from + n && i < w.Frames(); ++i) peak = std::max({peak, std::abs(int(w.l[i])), std::abs(int(w.r[i]))});
    return peak;
}

uint64_t Hash(const Wav& w, size_t at) {  // FNV-1a of a block's samples, both channels
    uint64_t h = 1469598103934665603ull;
    for (size_t i = at; i < at + kBlock; ++i) {
        h = (h ^ uint16_t(w.l[i])) * 1099511628211ull;
        h = (h ^ uint16_t(w.r[i])) * 1099511628211ull;
    }
    return h;
}

// Every block of REF that is not silence, by its hash and then its place.
class Index {
public:
    explicit Index(const Wav& ref) {
        if (ref.Frames() < kBlock) return;
        entries_.reserve(ref.Frames());
        for (size_t p = 0; p + kBlock <= ref.Frames(); ++p) {
            if (Peak(ref, p, kBlock) > kLoud) entries_.push_back({Hash(ref, p), p});
        }
        std::sort(entries_.begin(), entries_.end());
    }
    // Calls try_at(place) for the places of REF with this hash, the nearest to `near` first, within `reach` of it, until it
    // returns true (and then returns true) or kMaxCandidates were tried.
    template <class F>
    bool Visit(uint64_t hash, size_t near, size_t reach, F&& try_at) const {
        const auto lo = std::lower_bound(entries_.begin(), entries_.end(), std::pair<uint64_t, size_t>{hash, 0});
        const auto hi = std::upper_bound(entries_.begin(), entries_.end(), std::pair<uint64_t, size_t>{hash, SIZE_MAX});
        auto up = std::lower_bound(lo, hi, std::pair<uint64_t, size_t>{hash, near});
        auto down = up;
        const auto dist = [near](size_t p) { return p > near ? p - near : near - p; };
        for (size_t tried = 0; tried < kMaxCandidates; ++tried) {
            const bool can_down = down != lo, can_up = up != hi;
            if (!can_down && !can_up) return false;
            size_t place;
            if (can_up && (!can_down || dist(up->second) <= dist(std::prev(down)->second))) {
                place = (up++)->second;
            } else {
                place = (--down)->second;
            }
            if (dist(place) > reach) return false;  // (the nearest left is farther still)
            if (try_at(place)) return true;
        }
        return false;
    }

private:
    std::vector<std::pair<uint64_t, size_t>> entries_;
};

Result Align(const Wav& ref, const Wav& test) {
    Result res;
    const Index index(ref);
    const size_t search = size_t(kMaxSearchS * test.rate), reach = size_t(kMaxJumpS * ref.rate);
    // From TEST's frame `from` on: the first block that is in REF (equal for kConfirm frames), as near to REF's `near` as it is.
    const auto resync = [&](size_t from, size_t near, bool first, size_t* t_out, size_t* p_out) {
        for (size_t t = from; t + kConfirm <= test.Frames() && (first || t - from <= search); ++t) {
            if (Peak(test, t, kBlock) <= kLoud) continue;
            size_t found = SIZE_MAX;
            index.Visit(Hash(test, t), near, first ? SIZE_MAX : reach, [&](size_t p) {
                if (p + kConfirm > ref.Frames()) return false;
                for (size_t i = 0; i < kConfirm; ++i) {
                    if (!Equal(test, t + i, ref, p + i)) return false;
                }
                found = p;
                return true;
            });
            if (found != SIZE_MAX) {
                *t_out = t, *p_out = found;
                return true;
            }
        }
        return false;
    };
    size_t o = 0, g = 0;
    if (!resync(0, 0, true, &o, &g)) {
        res.end = "no sound of TEST is in REF";
        return res;
    }
    res.synced = true, res.test_start = o, res.ref_start = g;
    for (;;) {
        while (o < test.Frames() && g < ref.Frames() && Equal(test, o, ref, g)) ++o, ++g, ++res.matched;
        if (o >= test.Frames() || g >= ref.Frames()) {
            res.end = o >= test.Frames() ? "the end of TEST" : "the end of REF";
            break;
        }
        size_t t = 0, p = 0;
        if (!resync(o, g, false, &t, &p)) {
            res.end = test.Frames() - o < kConfirm + kBlock || ref.Frames() - g < kConfirm + kBlock
                          ? "near the end, too little left to resync"
                          : "no resync within the limits (the rest is not compared)";
            break;
        }
        Event e;
        e.test = o, e.test_len = t - o, e.ref = g, e.step = static_cast<long long>(p) - static_cast<long long>(g);
        e.peak = Peak(test, o, t - o);
        // Quiet on both sides (what TEST played, and what REF passed over or went back over): only the timing of a quiet stretch
        // changed. A resync lands on the first loud block, up to kBlock frames before a soft start's first loud sample, so the
        // step alone cannot tell a repeat there.
        const bool quiet = e.peak <= kLoud && Peak(ref, std::min(g, p), size_t(std::llabs(e.step))) <= kLoud;
        e.kind = quiet ? Event::Silence : e.step < 0 ? Event::Repeat : e.test_len == 0 ? Event::Skip : Event::Changed;
        res.events.push_back(e);
        o = t, g = p;
    }
    res.test_end = o, res.ref_end = g;
    return res;
}

// ---- the files ------------------------------------------------------------------------------------------------------------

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

void Print(const char* ref_path, const Wav& ref, const char* test_path, const Wav& test, const Result& res) {
    const double rate = ref.rate;
    std::printf("REF  %s: %.1f s at %d Hz\nTEST %s: %.1f s at %d Hz\n", ref_path, double(ref.Frames()) / rate, ref.rate, test_path,
                double(test.Frames()) / rate, test.rate);
    if (!res.synced) {
        std::printf("no common sound: %s\n", res.end.c_str());
        return;
    }
    const long long late = static_cast<long long>(res.test_start) - static_cast<long long>(res.ref_start);
    std::printf("first common sound: TEST frame %zu (%.3f s) is REF frame %zu (%.3f s): TEST is %lld frames (%.1f ms) %s\n",
                res.test_start, double(res.test_start) / rate, res.ref_start, double(res.ref_start) / rate, std::llabs(late),
                1000.0 * double(std::llabs(late)) / rate, late >= 0 ? "late" : "early");
    size_t counts[4] = {};
    for (const Event& e : res.events) ++counts[e.kind];
    if (!res.events.empty()) {
        std::printf("events (TEST frame and second, kind, TEST frames, REF frame, REF step, net frames added and ms, peak):\n");
    }
    for (size_t i = 0; i < res.events.size() && i < kMaxPrinted; ++i) {
        const Event& e = res.events[i];
        std::printf("  %9zu %9.3f s  %-8s %7zu  %9zu  %+8lld  %+8lld (%+.1f ms)  %5d\n", e.test, double(e.test) / rate,
                    KindName(e.kind), e.test_len, e.ref, e.step, e.Net(), 1000.0 * double(e.Net()) / rate, e.peak);
    }
    if (res.events.size() > kMaxPrinted) std::printf("  ... %zu more\n", res.events.size() - kMaxPrinted);
    const size_t span = res.test_end - res.test_start;
    std::printf("compared: TEST %zu to %zu, REF %zu to %zu; equal at the expected place: %zu of %zu TEST frames (%.4f %%); "
                "stopped: %s\n",
                res.test_start, res.test_end, res.ref_start, res.ref_end, res.matched, span,
                span ? 100.0 * double(res.matched) / double(span) : 0.0, res.end.c_str());
    std::printf("events: %zu (REPEAT %zu, SKIP %zu, SILENCE %zu, CHANGED %zu)\n", res.events.size(), counts[Event::Repeat],
                counts[Event::Skip], counts[Event::Silence], counts[Event::Changed]);
}

// ---- the self-test --------------------------------------------------------------------------------------------------------

constexpr int kTestRate = 32728;
constexpr double kPi = 3.14159265358979323846;

struct Random {
    uint64_t state;
    double Next() {  // 0 to 1
        state = state * 6364136223846793005ull + 1442695040888963407ull;
        return double(state >> 11) / double(1ull << 53);
    }
    double Signed() { return Next() * 2.0 - 1.0; }
    size_t Between(size_t lo, size_t hi) { return lo + size_t(Next() * double(hi - lo + 1)) % (hi - lo + 1); }
};

int16_t Clip(double v) { return int16_t(std::lround(std::clamp(v, -32768.0, 32767.0))); }

// Music-like sound: a few notes that change every quarter second, and some noise. Never exact silence.
Wav Music(size_t frames, uint64_t seed) {
    Wav w;
    w.rate = kTestRate;
    w.l.resize(frames), w.r.resize(frames);
    Random rnd{seed};
    double f[3] = {220, 330, 440}, ph[3] = {0, 0, 0};
    for (size_t i = 0; i < frames; ++i) {
        if (i % (kTestRate / 4) == 0) {
            for (double& x : f) x = 110.0 * std::pow(2.0, rnd.Next() * 4.0);
        }
        double v = 0;
        for (int k = 0; k < 3; ++k) {
            ph[k] += 2 * kPi * f[k] / kTestRate;
            v += std::sin(ph[k]);
        }
        const double noise = rnd.Signed() * 1500.0;
        w.l[i] = Clip(v * 5000.0 + noise);
        w.r[i] = Clip(v * 4000.0 - noise + 300.0);
    }
    return w;
}

// Makes TEST from REF and remembers what it planted, with where each event must be seen.
struct Builder {
    const Wav& ref;
    Wav test;
    size_t g = 0;
    std::vector<Event> planted;
    std::vector<size_t> slack;  // of each planted event: 0, where and how long exactly; else how far after it may be seen (only
                                // its net is then checked)
    explicit Builder(const Wav& r) : ref(r) { test.rate = r.rate; }
    void Put(int16_t l, int16_t r) { test.l.push_back(l), test.r.push_back(r); }
    void Zeros(size_t n) { for (size_t i = 0; i < n; ++i) Put(0, 0); }
    void CopyTo(size_t end) {
        for (; g < end; ++g) Put(ref.l[g], ref.r[g]);
    }
    void Plant(Event::Kind kind, size_t len, long long step, size_t late = 0) {
        Event e;
        e.kind = kind, e.test = test.Frames(), e.test_len = len, e.ref = g, e.step = step;
        planted.push_back(e), slack.push_back(late);
    }
    // Silence put into a quiet stretch of REF that ends in sound too soft to resync on: it is seen where the sound comes back,
    // `quiet_left` frames of REF later (up to kBlock frames before), as SILENCE, whatever its step.
    void SilenceInQuiet(size_t n, size_t quiet_left) { Plant(Event::Silence, n, 0, quiet_left + n + kBlock), Zeros(n); }
    void Silence(size_t n) { Plant(Event::Silence, n, 0), Zeros(n); }
    void Back(size_t n) { Plant(Event::Repeat, 0, -static_cast<long long>(n)), g -= n; }
    void Ahead(size_t n) { Plant(Event::Skip, 0, static_cast<long long>(n)), g += n; }
    void SilenceThenBack(size_t gap, size_t n) { Plant(Event::Repeat, gap, -static_cast<long long>(n)), Zeros(gap), g -= n; }
    void Fade(size_t half, size_t gap) {  // an underrun with a fade: out over `half`, silence, in over `half`
        Plant(Event::Changed, 2 * half + gap, static_cast<long long>(2 * half));
        for (size_t i = 0; i < half; ++i, ++g) {
            const double k = double(half - 1 - i) / double(half);
            Put(Clip(ref.l[g] * k), Clip(ref.r[g] * k));
        }
        Zeros(gap);
        for (size_t i = 0; i < half; ++i, ++g) {
            const double k = double(i) / double(half);
            Put(Clip(ref.l[g] * k), Clip(ref.r[g] * k));
        }
    }
    void Replace(size_t n, uint64_t seed) {  // other sound in place of REF's
        Plant(Event::Changed, n, static_cast<long long>(n));
        const Wav other = Music(n, seed);
        for (size_t i = 0; i < n; ++i) Put(other.l[i], other.r[i]);
        g += n;
    }
};

// Each planted event must be found once, of its kind, where it was planted (within kBlock frames for a changed stretch, whose
// first and last samples can equal REF's; up to its slack after it when it has one), with its net; and no other event may be found.
bool Check(const char* name, const Builder& b, size_t test_start, size_t ref_start) {
    const Result res = Align(b.ref, b.test);
    bool ok = res.synced && res.test_start == test_start && res.ref_start == ref_start;
    if (!ok) {
        std::printf("FAIL %s: first common sound %s TEST %zu REF %zu, expected TEST %zu REF %zu (%s)\n", name,
                    res.synced ? "at" : "not found;", res.test_start, res.ref_start, test_start, ref_start, res.end.c_str());
    }
    std::vector<bool> used(res.events.size(), false);
    size_t found = 0;
    for (size_t k = 0; k < b.planted.size(); ++k) {
        const Event& p = b.planted[k];
        const bool exact = b.slack[k] == 0 && p.kind != Event::Changed;
        const size_t before = exact ? 0 : kBlock;
        const size_t after = b.slack[k] ? b.slack[k] : before;
        bool hit = false;
        for (size_t i = 0; i < res.events.size() && !hit; ++i) {
            const Event& e = res.events[i];
            const bool near = e.test + before >= p.test && e.test <= p.test + after;
            if (used[i] || e.kind != p.kind || !near || e.Net() != p.Net()) continue;
            if (exact && (e.step != p.step || e.test_len != p.test_len)) continue;
            used[i] = hit = true;
        }
        if (hit) {
            ++found;
        } else {
            ok = false;
            std::printf("FAIL %s: missed %s at TEST %zu (REF %zu, %zu frames, step %+lld, net %+lld)\n", name, KindName(p.kind), p.test,
                        p.ref, p.test_len, p.step, p.Net());
        }
    }
    for (size_t i = 0; i < res.events.size(); ++i) {
        if (used[i]) continue;
        ok = false;
        const Event& e = res.events[i];
        std::printf("FAIL %s: an event too many: %s at TEST %zu (REF %zu, %zu frames, step %+lld, net %+lld)\n", name, KindName(e.kind),
                    e.test, e.ref, e.test_len, e.step, e.Net());
    }
    std::printf("%s %s: %zu of %zu planted events found, %zu found in all\n", ok ? "ok  " : "FAIL", name, found, b.planted.size(),
                res.events.size());
    return ok;
}

bool SelfTest() {
    bool ok = true;
    {  // the same sound, late and with the same silence inside: nothing to report
        Wav ref = Music(200000, 1);
        std::fill(ref.l.begin() + 30000, ref.l.begin() + 32000, int16_t{0});
        std::fill(ref.r.begin() + 30000, ref.r.begin() + 32000, int16_t{0});
        Builder b(ref);
        b.Zeros(1000), b.CopyTo(ref.Frames()), b.Zeros(300);
        ok &= Check("same sound, late", b, 1000, 0);
    }
    {  // one of each kind, in order
        const Wav ref = Music(300000, 2);
        Builder b(ref);
        b.Zeros(1000);
        b.CopyTo(50000), b.Silence(700);
        b.CopyTo(80000), b.Back(1500);
        b.CopyTo(120000), b.Ahead(2000);
        b.CopyTo(160000), b.Fade(64, 300);
        b.CopyTo(200000), b.Replace(500, 99);
        b.CopyTo(230000), b.SilenceThenBack(400, 900);
        b.CopyTo(250000), b.Back(100);
        b.CopyTo(ref.Frames());
        ok &= Check("one of each kind", b, 1000, 0);
    }
    {  // an underrun's silence in a quiet stretch (a load) that ends in a soft start: SILENCE, not a repeat (the console's run D1,
       // 44 s: 64 frames, and the first sample above kLoud the 12th of the sound)
        Wav ref = Music(200000, 4);
        for (size_t i = 60000; i < 62000; ++i) ref.l[i] = ref.r[i] = 0;
        for (size_t i = 0; i < 40; ++i) ref.l[62000 + i] = ref.r[62000 + i] = int16_t(i < 11 ? 5 * i : 3 * i);  // under kLoud
        ref.l[62011] = -74;  // the 12th sample is loud, as in D1
        Builder b(ref);
        b.Zeros(500);
        b.CopyTo(61000), b.SilenceInQuiet(64, 1000);
        b.CopyTo(ref.Frames());
        ok &= Check("silence put into a quiet stretch", b, 500, 0);
    }
    {  // 60 s with 40 events of random kinds and sizes
        const Wav ref = Music(size_t(kTestRate) * 60, 3);
        Builder b(ref);
        Random rnd{7};
        b.Zeros(23808);
        size_t at = 20000;
        for (int i = 0; i < 40; ++i) {
            at += rnd.Between(20000, 40000);
            b.CopyTo(at);
            switch (rnd.Between(0, 5)) {
                case 0: b.Silence(rnd.Between(50, 5000)); break;
                case 1: b.Back(rnd.Between(100, 20000)); break;
                case 2: b.Ahead(rnd.Between(100, 5000)); at = b.g; break;
                case 3: b.Fade(rnd.Between(16, 128), rnd.Between(50, 2000)); at = b.g; break;
                case 4: b.Replace(rnd.Between(100, 3000), 1000 + uint64_t(i)); at = b.g; break;
                default: b.SilenceThenBack(rnd.Between(100, 2000), rnd.Between(100, 5000)); break;
            }
        }
        b.CopyTo(ref.Frames());
        ok &= Check("60 s, 40 random events", b, 23808, 0);
    }
    std::printf("%s\n", ok ? "self-test: PASS" : "self-test: FAIL");
    return ok;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc == 2 && std::strcmp(argv[1], "--self-test") == 0) return SelfTest() ? 0 : 1;
    if (argc != 3) {
        std::fprintf(stderr, "usage: audio_align REF.wav TEST.wav | audio_align --self-test\n");
        return 2;
    }
    Wav ref, test;
    std::string error;
    if (!Load(argv[1], &ref, &error) || !Load(argv[2], &test, &error)) {
        std::fprintf(stderr, "audio_align: %s\n", error.c_str());
        return 2;
    }
    if (ref.rate != test.rate) {
        std::fprintf(stderr, "audio_align: the rates differ (%d and %d Hz): the comparison is sample for sample\n", ref.rate, test.rate);
        return 2;
    }
    Print(argv[1], ref, argv[2], test, Align(ref, test));
    return 0;
}
