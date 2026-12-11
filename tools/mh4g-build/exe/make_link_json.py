"""Turns the NRO's link command (ninja -t commands, from the build that made the prebuilt set) into link.json: the same command
with the build's paths replaced by placeholders ({PREBUILT}, {TOOLCHAIN}, {LIBCODE}, {ELF}, {NACP}, {NRO}) that the .exe fills in.
usage: make_link_json.py <commands file> <out json>"""
import json
import re
import shlex
import sys

lines = [l for l in open(sys.argv[1], encoding="utf-8").read().splitlines() if l.strip()]
link = next(l for l in lines if "aarch64-none-elf-g++" in l and "-o bin/" in l)
args = shlex.split(link.replace(": &&", "").replace("&& :", ""), posix=True)
out = []
for a in args:
    if a in ("&&", ":"):
        continue
    m = re.match(r".*/lib/(libmh4n_\w+)\.a$", a)
    if m and ("build-mh4n" in a or a.startswith("lib/")):
        out.append("{PREBUILT}/lib/" + m.group(1) + ".a"); continue
    m = re.match(r"/nxvk/switch/build/cross/.*/(lib\w+\.a)$", a)
    if m:
        out.append("{PREBUILT}/nxvk/" + m.group(1)); continue
    m = re.match(r"/opt/devkitpro/portlibs/switch/lib/(lib\w+\.a)$", a)
    if m:
        out.append("{PREBUILT}/nxvk/" + m.group(1)); continue
    if a == "/code/g1rt/libcode.a":
        out.append("{LIBCODE}"); continue
    if a.endswith("nvk_compat.o"):
        out.append("{PREBUILT}/obj/nvk_compat.o"); continue
    if a.endswith("/main.o") or a == "runner/CMakeFiles/mh4u_native_runner_nx.dir/main.o":
        out.append("{PREBUILT}/obj/main.o"); continue
    if a.endswith("switch_entry.o"):
        out.append("{PREBUILT}/obj/switch_entry.o"); continue
    if a == "lib/libmh4n_fmt.a":
        out.append("{PREBUILT}/lib/libmh4n_fmt.a"); continue
    if a.startswith("-L/opt/devkitpro/libnx"):
        out.append("-L{TOOLCHAIN}/libnx/lib"); continue
    if a.startswith("-L/opt/devkitpro/portlibs"):
        continue
    if a.startswith("-specs="):
        out.append("-specs={TOOLCHAIN}/libnx/switch.specs"); continue
    if a == "/opt/devkitpro/devkitA64/bin/aarch64-none-elf-g++":
        out.append("{TOOLCHAIN}/devkitA64/bin/aarch64-none-elf-g++.exe"); continue
    if a.startswith("bin/") and a.endswith(".elf"):
        out.append("{ELF}"); continue
    out.append(a)
leftover = [a for a in out if a.startswith("/") and not a.startswith("{")]
if leftover:
    sys.exit("paths left in the link command: " + " ".join(leftover[:5]))
nacp = next(shlex.split(l)[l.split().index("--create"):] for l in lines if "nacptool" in l)
nacp_cmd = ["{TOOLCHAIN}/tools/bin/nacptool.exe"] + [x if not x.endswith(".nacp") else "{NACP}" for x in nacp]
e2n = next(shlex.split(l.split("&&", 1)[1]) if "&&" in l else shlex.split(l) for l in lines if "elf2nro" in l)
e2n = e2n[e2n.index("/opt/devkitpro/tools/bin/elf2nro"):]
e2n_cmd = ["{TOOLCHAIN}/tools/bin/elf2nro.exe", "{ELF}", "{NRO}", "--icon={TOOLCHAIN}/libnx/default_icon.jpg", "--nacp={NACP}"]
json.dump({"link": out, "nacp": nacp_cmd, "elf2nro": e2n_cmd}, open(sys.argv[2], "w", encoding="utf-8", newline="\n"), indent=1)
print("link command:", len(out), "arguments;", sum(1 for a in out if a.startswith("{PREBUILT}")), "prebuilt inputs")
