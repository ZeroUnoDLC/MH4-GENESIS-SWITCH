#!/usr/bin/env python3
"""Generate runtime/dekopon/patches/0010-dekopon-y2r-neon.patch (S3-10).

The game asks the Y2R hardware for YUV-to-RGB conversions while its intro video plays, and Dekopon
does them on the emulation thread inside the IPC request: ~4.4 ms each in E50 (478 of them over
~15 s, mh4g-svc y2r:u 0x0026; E53 corrected E50's reading that they came once a second in play). This patch converts each 8-pixel run with NEON (AArch64) in the four planar
formats (YUV422 and YUV420, 8 and 16 bits; the 16-bit ones arrive as bytes after ReceiveData),
with the same integer steps as the scalar code, so the output is the same bit for bit. The
interleaved YUYV422 format keeps the scalar code.

- Self-check: the first 32 conversions also run the scalar code on every strip and compare. One
  mismatching strip turns NEON off for the rest of the run and keeps the scalar result.
  `mh4g-y2r check:` reports it once.
- Report: every 64 conversions, `mh4g-y2r` gives their mean and longest time and the last one's
  size and formats, so the gain is measured directly and not only through the slow-SVC report.

The idea of a NEON Y2R comes from 4u-native (docs/research/4u-native.md); this code is written
here over Dekopon's own y2r.cpp (Citra's, GPLv2 or later), not taken from that project.

Reads the pinned Dekopon file from git (HEAD of the tree given), applies anchored edits and writes
a unified diff relative to the tree's root. Every anchor must occur exactly once. The file is not
touched by 0001, 0005, 0006 or 0007.

usage: dekopon_y2r.py <dekopon tree> <output patch>
"""
import difflib
import subprocess
import sys

PATH = "src/core/hw/y2r.cpp"

NEON = r'''
// MH4 Genesis S3-10: the conversion of ConvertYUVToRGB for 8 pixels at a time, with NEON. Same
// integer steps (products of 8-bit samples and 16-bit coefficients in 32 bits, arithmetic shifts,
// clamp), so the same result bit for bit; the self-check below compares the first conversions.
// Planar formats only: their Y, U and V are bytes here, and a row's U and V start at an even
// sample, since widths are multiples of 8.
#if defined(__aarch64__)
template <InputFormat input_format>
static void ConvertYUVToRGBNeon(const u8* input_Y, const u8* input_U, const u8* input_V,
                                ImageTile output[], unsigned int width, unsigned int height,
                                const CoefficientSet& c) {
    const int32x4_t r_offset = vdupq_n_s32(c[5] + 0x18);
    const int32x4_t g_offset = vdupq_n_s32(c[6] + 0x18);
    const int32x4_t b_offset = vdupq_n_s32(c[7] + 0x18);
    const int32x4_t lowest = vdupq_n_s32(0);
    const int32x4_t highest = vdupq_n_s32(0xFF);
    const auto convert = [&](int16x4_t Y, int16x4_t U, int16x4_t V) {
        const int32x4_t cY = vmull_n_s16(Y, c[0]);
        int32x4_t r = vmlal_n_s16(cY, V, c[1]);
        int32x4_t g = vmlsl_n_s16(vmlsl_n_s16(cY, V, c[2]), U, c[3]);
        int32x4_t b = vmlal_n_s16(cY, U, c[4]);
        r = vaddq_s32(vshrq_n_s32(r, 3), r_offset);
        g = vaddq_s32(vshrq_n_s32(g, 3), g_offset);
        b = vaddq_s32(vshrq_n_s32(b, 3), b_offset);
        r = vminq_s32(vmaxq_s32(vshrq_n_s32(r, 5), lowest), highest);
        g = vminq_s32(vmaxq_s32(vshrq_n_s32(g, 5), lowest), highest);
        b = vminq_s32(vmaxq_s32(vshrq_n_s32(b, 5), lowest), highest);
        uint32x4_t rgb = vshlq_n_u32(vreinterpretq_u32_s32(r), 24);
        rgb = vorrq_u32(rgb, vshlq_n_u32(vreinterpretq_u32_s32(g), 16));
        return vorrq_u32(rgb, vshlq_n_u32(vreinterpretq_u32_s32(b), 8));
    };
    // Four chroma samples, each for two pixels in a row.
    const auto chroma = [](const u8* samples) {
        u32 four;
        std::memcpy(&four, samples, sizeof(four));
        const uint8x8_t once = vreinterpret_u8_u32(vdup_n_u32(four));
        return vreinterpretq_s16_u16(vmovl_u8(vzip1_u8(once, once)));
    };
    for (unsigned int y = 0; y < height; ++y) {
        const u8* row_Y = input_Y + y * width;
        unsigned int chroma_row;
        if constexpr (input_format == InputFormat::YUV422_Indiv8 ||
                      input_format == InputFormat::YUV422_Indiv16) {
            chroma_row = (y * width) / 2;
        } else {
            chroma_row = ((y / 2) * width) / 2;
        }
        const u8* row_U = input_U + chroma_row;
        const u8* row_V = input_V + chroma_row;
        for (unsigned int x = 0; x < width; x += 8) {
            const int16x8_t Y = vreinterpretq_s16_u16(vmovl_u8(vld1_u8(row_Y + x)));
            const int16x8_t U = chroma(row_U + x / 2);
            const int16x8_t V = chroma(row_V + x / 2);
            u32* out = &output[x / 8][y * 8];
            vst1q_u32(out, convert(vget_low_s16(Y), vget_low_s16(U), vget_low_s16(V)));
            vst1q_u32(out + 4, convert(vget_high_s16(Y), vget_high_s16(U), vget_high_s16(V)));
        }
    }
}
#endif

namespace Mh4g {

constexpr unsigned CHECK_CONVERSIONS = 32; // the first ones also run the scalar code
constexpr unsigned REPORT_EVERY = 64;

// The emulation thread runs every conversion (inside y2r:u's StartConversion).
struct Stats {
    bool neon = true;             // off for good after a mismatching strip
    unsigned conversions = 0;
    unsigned checked_strips = 0;
    unsigned bad_strips = 0;
    unsigned window = 0;          // conversions since the last report
    u64 window_us = 0;
    u64 window_max_us = 0;
};
Stats g_stats;

} // namespace Mh4g

/// One strip through NEON when it can, checked against the scalar code during the first
/// conversions; otherwise the scalar code.
template <InputFormat input_format>
static void ConvertStrip(const u8* input_Y, const u8* input_U, const u8* input_V,
                         ImageTile output[], unsigned int width, unsigned int height,
                         const CoefficientSet& coefficients) {
#if defined(__aarch64__)
    if constexpr (input_format != InputFormat::YUYV422_Interleaved) {
        if (Mh4g::g_stats.neon) {
            const std::size_t num_tiles = width / 8; // as PerformConversion's
            ConvertYUVToRGBNeon<input_format>(input_Y, input_U, input_V, output, width, height,
                                              coefficients);
            if (Mh4g::g_stats.conversions < Mh4g::CHECK_CONVERSIONS) {
                static ImageTile reference[MAX_TILES];
                ConvertYUVToRGB<input_format>(input_Y, input_U, input_V, reference, width, height,
                                              coefficients);
                ++Mh4g::g_stats.checked_strips;
                for (std::size_t i = 0; i < num_tiles; ++i) {
                    if (std::memcmp(reference[i].data(), output[i].data(),
                                    height * 8 * sizeof(u32)) != 0) {
                        ++Mh4g::g_stats.bad_strips;
                        Mh4g::g_stats.neon = false;
                        std::copy(reference, reference + num_tiles, output);
                        break;
                    }
                }
            }
            return;
        }
    }
#endif
    ConvertYUVToRGB<input_format>(input_Y, input_U, input_V, output, width, height, coefficients);
}

namespace Mh4g {

/// After each conversion: the self-check's verdict once, and the timing report.
void NoteConversion(const ConversionConfiguration& cvt,
                    std::chrono::steady_clock::time_point start) {
    const u64 us = static_cast<u64>(std::chrono::duration_cast<std::chrono::microseconds>(
                                        std::chrono::steady_clock::now() - start)
                                        .count());
    ++g_stats.conversions;
    if (g_stats.conversions == CHECK_CONVERSIONS) {
        std::printf("mh4g-y2r check: %u conversions, %u strips compared, %u mismatching; neon %s\n",
                    g_stats.conversions, g_stats.checked_strips, g_stats.bad_strips,
                    g_stats.neon ? "on" : "OFF");
        std::fflush(stdout);
    }
    ++g_stats.window;
    g_stats.window_us += us;
    g_stats.window_max_us = std::max(g_stats.window_max_us, us);
    if (g_stats.window == REPORT_EVERY) {
        std::printf("mh4g-y2r n=%u mean_us=%llu max_us=%llu last=%ux%u in=%u out=%u rot=%u "
                    "align=%u neon=%d\n",
                    g_stats.window,
                    static_cast<unsigned long long>(g_stats.window_us / g_stats.window),
                    static_cast<unsigned long long>(g_stats.window_max_us),
                    static_cast<unsigned>(cvt.input_line_width),
                    static_cast<unsigned>(cvt.input_lines),
                    static_cast<unsigned>(cvt.input_format),
                    static_cast<unsigned>(cvt.output_format), static_cast<unsigned>(cvt.rotation),
                    static_cast<unsigned>(cvt.block_alignment), g_stats.neon ? 1 : 0);
        std::fflush(stdout);
        g_stats.window = 0;
        g_stats.window_us = 0;
        g_stats.window_max_us = 0;
    }
}

} // namespace Mh4g
'''

EDITS = [
    ("#include <memory>\n",
     "#include <chrono>\n#include <cstdio>\n#include <cstring>\n#include <memory>\n"),
    ('#include "core/memory.h"\n',
     '#include "core/memory.h"\n'
     "#if defined(__aarch64__)\n"
     "#include <arm_neon.h> // MH4 Genesis S3-10\n"
     "#endif\n"),
    ("                   ((u32)std::clamp(b >> 5, 0, 0xFF) << 8);\n"
     "        }\n"
     "    }\n"
     "}\n",
     "                   ((u32)std::clamp(b >> 5, 0, 0xFF) << 8);\n"
     "        }\n"
     "    }\n"
     "}\n" + NEON),
    ("    MICROPROFILE_SCOPE(Y2R_PerformConversion);\n",
     "    MICROPROFILE_SCOPE(Y2R_PerformConversion);\n"
     "    const auto mh4g_start = std::chrono::steady_clock::now(); // MH4 Genesis S3-10\n"),
]
# The four planar formats go through ConvertStrip; YUYV422 keeps its call.
for fmt in ("YUV422_Indiv8", "YUV420_Indiv8", "YUV422_Indiv16", "YUV420_Indiv16"):
    EDITS.append((
        f"            ConvertYUVToRGB<InputFormat::{fmt}>(input_Y, input_U, input_V, tiles.get(),\n",
        f"            ConvertStrip<InputFormat::{fmt}>(input_Y, input_U, input_V, tiles.get(),\n"))
EDITS.append((
    '            UNREACHABLE_MSG("Unknown Y2R output format {}", cvt.output_format);\n'
    "            return;\n"
    "        }\n"
    "    }\n"
    "}\n",
    '            UNREACHABLE_MSG("Unknown Y2R output format {}", cvt.output_format);\n'
    "            return;\n"
    "        }\n"
    "    }\n"
    "    Mh4g::NoteConversion(cvt, mh4g_start); // MH4 Genesis S3-10\n"
    "}\n"))


def pinned(tree, path):
    """The file as the pinned Dekopon commit has it."""
    return subprocess.run(["git", "-C", tree, "show", f"HEAD:{path}"], check=True,
                          capture_output=True, text=True).stdout


def apply(text):
    for old, new in EDITS:
        count = text.count(old)
        if count != 1:
            sys.exit(f"{PATH}: 0010 anchor found {count} times:\n{old}")
        text = text.replace(old, new)
    return text


def main():
    tree, out_path = sys.argv[1], sys.argv[2]
    original = pinned(tree, PATH)
    patched = apply(original)
    out = list(difflib.unified_diff(original.splitlines(keepends=True),
                                    patched.splitlines(keepends=True),
                                    fromfile=f"a/{PATH}", tofile=f"b/{PATH}"))
    with open(out_path, "w", newline="\n") as f:
        f.writelines(out)
    print(f"wrote {out_path}: {len(out)} lines")


if __name__ == "__main__":
    main()
