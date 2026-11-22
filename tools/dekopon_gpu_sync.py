#!/usr/bin/env python3
"""Generate runtime/dekopon/patches/0006-dekopon-gpu-sync.patch (ADR-002, S2-23).

The definitive changes to Dekopon's GPU synchronization that ADR-002 accepts. Unlike 0005 they do
not depend on the profiler, so every build of the hybrid applies them. They are added one step at
a time, each verified on the console:

- Step 1: RendererVulkan::SwapBuffers submits a VBlank that brought no new frame with
  Scheduler::Flush instead of Scheduler::Finish, as the presenting path does. Finish made the GPU
  thread wait for the whole GPU on every repeated VBlank (E33).

Reads the pinned Dekopon files from git (HEAD of the tree given), applies anchored edits and
writes a unified diff relative to the tree's root. Every anchor must occur exactly once.
tools/dekopon_zones.py builds 0005 on top of these edits. None of the files is touched by 0001.

usage: dekopon_gpu_sync.py <dekopon tree> <output patch>
"""
import difflib
import subprocess
import sys

EDITS = {
    "src/video_core/renderer_vulkan/renderer_vulkan.cpp": [
        ("    if (!screenRendered) {\n"
         "        scheduler.Finish();\n"
         "    }\n",
         "    if (!screenRendered) {\n"
         "        // MH4 Genesis ADR-002: submit without waiting for the GPU, as the presenting path\n"
         "        // does. Finish here made the GPU thread wait for the whole GPU on every VBlank that\n"
         "        // repeated a frame (E33).\n"
         "        scheduler.Flush();\n"
         "    }\n"),
    ],
}


def pinned(tree, path):
    """The file as the pinned Dekopon commit has it."""
    return subprocess.run(["git", "-C", tree, "show", f"HEAD:{path}"], check=True,
                          capture_output=True, text=True).stdout


def apply(path, text):
    """The text with this patch's edits for path applied (unchanged for other files)."""
    for old, new in EDITS.get(path, []):
        count = text.count(old)
        if count != 1:
            sys.exit(f"{path}: 0006 anchor found {count} times:\n{old}")
        text = text.replace(old, new)
    return text


def main():
    tree, out_path = sys.argv[1], sys.argv[2]
    out = []
    for path in EDITS:
        original = pinned(tree, path)
        out.extend(difflib.unified_diff(original.splitlines(keepends=True),
                                        apply(path, original).splitlines(keepends=True),
                                        fromfile=f"a/{path}", tofile=f"b/{path}"))
    with open(out_path, "w", newline="\n") as f:
        f.writelines(out)
    print(f"wrote {out_path}: {len(out)} lines")


if __name__ == "__main__":
    main()
