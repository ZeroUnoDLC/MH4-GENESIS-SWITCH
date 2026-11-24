"""Adapt copies of upstream's port/src (MH4UltimateDC 68251476) to Horizon in argv[1]. `git diff`
in that copy is runtime/dekopon/patches/0002-mh4u-port-switch.patch. tools/g06_hybrid.sh `port`
stages the copy the patch applies to.

It reproduces the 0002 of G06 to S2-25 byte for byte (S3-02 moved it from a scratch folder to
tools/). S3-02 adds the fastmem arena of ADR-003 (M1): SetPageTable gives the recompiled code
Dekopon's arena and its map of mirrored pages (recomp.h of patches/0008). S3-07 times each
system call for the hybrid's report of slow ones (MH4G::BeforeSvc and AfterSvc). S3-06 exports
mh4g_set_hook, so the hybrid can use the hook points the recompiled code already has.

usage (on a git copy of arm_recomp.h, arm_recomp.cpp, fiber.h, fiber.cpp and fiber_arm64.S):
    python3 port_switch.py <copy> && git -C <copy> diff > 0002-mh4u-port-switch.patch
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, fn):
    path = root / rel
    text = path.read_text()
    new = fn(text)
    assert new != text, rel
    path.write_text(new)


def once(text, old, new, count=1):
    assert text.count(old) == count, (old[:60], text.count(old))
    return text.replace(old, new, 1)


def guard(text, block):
    return once(text, block, "#ifndef __SWITCH__\n" + block + "#endif\n")


def arm_recomp_h(s):
    anchor = "    static void SetCode(const RCodeInfo& info);\n"
    return once(s, anchor, anchor +
                "#ifdef __SWITCH__\n"
                "    /// Switch: the code is linked into the executable together with rc_dll.c (Horizon has\n"
                "    /// no dlopen); registers it through rc_code_init with this backend's callbacks.\n"
                "    static bool InitStaticCode(std::string& error);\n"
                "#endif\n")


def arm_recomp_cpp(s):
    s = once(s, "#include <algorithm>\n", "#include <algorithm>\n#include <cstdio>\n")
    s = guard(s, '#include "core/arm/dyncom/arm_dyncom.h"\n#include "core/arm/skyeye_common/armstate.h"\n')
    s = guard(s, '#include "hooks.h"\n')
    s = guard(s, '#include "common/dynamic_library.h"\n')
    s = once(s, "namespace Port {\n\nnamespace {\n",
             "#ifdef __SWITCH__\n"
             "// The executable also links rc_dll.c, which defines the rc_* functions the generated code\n"
             "// calls; this backend's callbacks reach it through RHost under names of their own.\n"
             "#define RC_HOST(name) mh4g_host_##name\n"
             'extern "C" int rc_code_init(const RHost* host, RCodeInfo* info);\n'
             "#else\n"
             "#define RC_HOST(name) name\n"
             "#endif\n\n"
             "namespace Port {\n\nnamespace {\n")
    s = guard(s, "/// Keeps a loaded code library mapped.\nstd::unique_ptr<Common::DynamicLibrary> g_library;\n")
    start = s.index("bool ARM_Recomp::LoadCode(")
    end = s.index("// ── execution")
    s = s[:start] + "#ifndef __SWITCH__\n" + s[start:end] + "#endif\n\n" + s[end:]
    s = once(s, "void ARM_Recomp::Interpret(u32 target) {\n",
             "void ARM_Recomp::Interpret(u32 target) {\n"
             "#ifdef __SWITCH__\n"
             "    // Dekopon builds no interpreter (DynCom): strict mode (G06 decision A).\n"
             '    Fail(fmt::format("strict mode: {:08X} is not recompiled code (lr {:08X})", target,\n'
             "                     ctx->r[14]));\n"
             "#else\n")
    s = once(s, "    rc_apply_rounding(ctx->fpscr);\n}\n\nbool ARM_Recomp::ExitsThread() const {\n",
             "    rc_apply_rounding(ctx->fpscr);\n#endif\n}\n\nbool ARM_Recomp::ExitsThread() const {\n")
    s = once(s, '    LOG_CRITICAL(Core_ARM11, "recompiled code: {}", message);\n',
             '    LOG_CRITICAL(Core_ARM11, "recompiled code: {}", message);\n'
             "#ifdef __SWITCH__\n"
             '    std::printf("mh4g: recompiled code: %s\\n", message.c_str());\n'
             "    std::fflush(stdout);\n"
             "#endif\n")
    s = host_stats(s)
    s = arena(s)
    s = slow_svcs(s)
    for old, name in [("void rc_call(RCtx* ctx, u32 target) {", "rc_call"),
                      ("void rc_svc(RCtx* ctx, u32 imm, u32 next_pc) {", "rc_svc"),
                      ("void rc_trap(RCtx* ctx, u32 pc, u32 kind) {", "rc_trap"),
                      ("void rc_bad_return(RCtx* ctx, u32 got, u32 expected) {", "rc_bad_return"),
                      ("void rc_budget(RCtx* ctx) {", "rc_budget"),
                      ("u32 rc_slow_read(RCtx* ctx, u32 a, u32 size) {", "rc_slow_read"),
                      ("void rc_slow_write(RCtx* ctx, u32 a, u32 v, u32 size) {", "rc_slow_write")]:
        s = once(s, old, old.replace(f"{name}(", f"RC_HOST({name})(", 1))
    return s + (
        "\n#ifdef __SWITCH__\n"
        "bool Port::ARM_Recomp::InitStaticCode(std::string& error) {\n"
        "    static const RHost host{RC_HOST_VERSION,          sizeof(RCtx),\n"
        "                            RC_HOST(rc_call),         RC_HOST(rc_svc),\n"
        "                            RC_HOST(rc_trap),         RC_HOST(rc_bad_return),\n"
        "                            RC_HOST(rc_budget),       RC_HOST(rc_slow_read),\n"
        "                            RC_HOST(rc_slow_write),   /*preempt_flag=*/nullptr};\n"
        "    RCodeInfo info{};\n"
        "    if (!rc_code_init(&host, &info)) {\n"
        '        error = "rc_code_init rejected this backend (RC_HOST_VERSION or sizeof(RCtx) differ)";\n'
        "        return false;\n"
        "    }\n"
        "    SetCode(info);\n"
        "    return true;\n"
        "}\n"
        "\n"
        "// MH4 Genesis S3-06: the hybrid's hooks on the game's functions (runtime/dekopon/mh4g_hooks.cpp)\n"
        "// go through the code library's set_hook. Nonzero if addr is one of its hook points.\n"
        'extern "C" int mh4g_set_hook(u32 addr, RHookFn hook) {\n'
        "    return Port::g_code.set_hook ? Port::g_code.set_hook(addr, hook) : 0;\n"
        "}\n"
        "#endif\n")


HOST_STATS = r'''
#ifdef MH4G_RC_STATS
// MH4 Genesis S2-13 (diagnostic build only): what the recompiled code costs on the host side,
// read by runtime/dekopon through mh4g_host_stats(). Times are steady_clock nanoseconds.
#include <chrono>
namespace {
enum HostStat : unsigned {
    HOST_SLOW_NS,       // inside SlowRead/SlowWrite (Azahar's memory system)
    HOST_SLOW_N,
    HOST_SVC_NS,        // inside Svc(), without the time parked in YieldToHost
    HOST_SVC_KERNEL_NS, // of which inside the kernel's CallSVC
    HOST_SVC_N,
    HOST_YIELDS,        // guest fiber -> host fiber switches
    HOST_EXECUTES,      // Run/Step slices
    HOST_STAT_COUNT
};
constexpr unsigned HOST_SVC_IDS = 128; // then one counter per SVC number
u64 g_host_stats[HOST_STAT_COUNT + HOST_SVC_IDS];
u64 HostNow() {
    return static_cast<u64>(std::chrono::duration_cast<std::chrono::nanoseconds>(
                                std::chrono::steady_clock::now().time_since_epoch())
                                .count());
}
struct HostTimer {
    unsigned stat;
    u64 start = HostNow();
    explicit HostTimer(unsigned s) : stat(s) {}
    ~HostTimer() {
        g_host_stats[stat] += HostNow() - start;
    }
};
} // namespace
extern "C" unsigned mh4g_host_stats(u64* out, unsigned max) {
    constexpr unsigned n = HOST_STAT_COUNT + HOST_SVC_IDS;
    for (unsigned i = 0; i < n && i < max; ++i) {
        out[i] = g_host_stats[i];
    }
    return n;
}
#define MH4G_COUNT(k) (++g_host_stats[(k)])
#define MH4G_TIMED(k) const HostTimer mh4g_timer_{(k)}
#define MH4G_SVC_BEGIN(imm)                                                                   \
    u64 mh4g_svc_start = HostNow();                                                           \
    ++g_host_stats[HOST_SVC_N];                                                               \
    ++g_host_stats[HOST_STAT_COUNT + ((imm) & (HOST_SVC_IDS - 1))]
#define MH4G_SVC_PAUSE() (g_host_stats[HOST_SVC_NS] += HostNow() - mh4g_svc_start)
#define MH4G_SVC_RESUME() (mh4g_svc_start = HostNow())
#define MH4G_KERNEL_BEGIN() const u64 mh4g_kernel_start = HostNow()
#define MH4G_KERNEL_END() (g_host_stats[HOST_SVC_KERNEL_NS] += HostNow() - mh4g_kernel_start)
#else
#define MH4G_COUNT(k) ((void)0)
#define MH4G_TIMED(k) ((void)0)
#define MH4G_SVC_BEGIN(imm) ((void)0)
#define MH4G_SVC_PAUSE() ((void)0)
#define MH4G_SVC_RESUME() ((void)0)
#define MH4G_KERNEL_BEGIN() ((void)0)
#define MH4G_KERNEL_END() ((void)0)
#endif
'''


def host_stats(s):
    s = once(s, "namespace Port {\n\nnamespace {\n", HOST_STATS.lstrip("\n") + "\nnamespace Port {\n\nnamespace {\n")
    s = once(s, "void ARM_Recomp::YieldToHost() {\n",
             "void ARM_Recomp::YieldToHost() {\n    MH4G_COUNT(HOST_YIELDS);\n")
    s = once(s, "    if (break_flag || HasFailed() || !loaded) {\n        return;\n    }\n    if (!host) {\n",
             "    if (break_flag || HasFailed() || !loaded) {\n        return;\n    }\n"
             "    MH4G_COUNT(HOST_EXECUTES);\n    if (!host) {\n")
    for head in ("u32 ARM_Recomp::SlowRead(u32 addr, u32 size) {\n",
                 "void ARM_Recomp::SlowWrite(u32 addr, u32 value, u32 size) {\n"):
        s = once(s, head, head + "    MH4G_TIMED(HOST_SLOW_NS);\n    MH4G_COUNT(HOST_SLOW_N);\n")
    s = once(s, "void ARM_Recomp::Svc(u32 imm, u32 next_pc) {\n    SyncTicks();\n",
             "void ARM_Recomp::Svc(u32 imm, u32 next_pc) {\n    MH4G_SVC_BEGIN(imm);\n    SyncTicks();\n")
    s = once(s, "    svc_context.CallSVC(imm);\n",
             "    MH4G_KERNEL_BEGIN();\n    svc_context.CallSVC(imm);\n    MH4G_KERNEL_END();\n")
    return once(s,
                "        // threads during the call: park this one until its context is loaded again.\n"
                "        YieldToHost();\n    }\n"
                "    slice_start = ctx->budget = GetTimer().GetDowncount();\n"
                "    rc_apply_rounding(ctx->fpscr);\n}\n",
                "        // threads during the call: park this one until its context is loaded again.\n"
                "        MH4G_SVC_PAUSE();\n        YieldToHost();\n        MH4G_SVC_RESUME();\n    }\n"
                "    slice_start = ctx->budget = GetTimer().GetDowncount();\n"
                "    rc_apply_rounding(ctx->fpscr);\n    MH4G_SVC_PAUSE();\n}\n")


def arena(s):
    """ADR-003 (M1): the arena and its page map in the RCtx fields recomp.h reads (patches/0008).
    Dekopon designates the application's page table before the cores get it (System::Load calls
    EnableFastmem before SetCurrentProcess), so SetPageTable sees the arena already."""
    s = once(s, '#include "core/memory.h"\n',
             '#include "core/memory.h"\n'
             "#ifdef __SWITCH__\n"
             '#include "core/arm/dynarmic/horizon_fastmem.h"\n'
             "#endif\n")
    return once(s,
                "    ctx->pages = page_table ? page_table->GetPointerArray().data() : nullptr;\n}\n",
                "    ctx->pages = page_table ? page_table->GetPointerArray().data() : nullptr;\n"
                "#ifdef __SWITCH__\n"
                "    // MH4 Genesis ADR-003 (M1): Dekopon's fastmem arena for this page table, if it made\n"
                "    // one, and its map of the pages it mirrors; recomp.h reaches those pages at arena +\n"
                "    // guest address. Without an arena the map is all zeros, and every access takes the\n"
                "    // page table path as before.\n"
                "    static const std::vector<u8> no_arena(Memory::PAGE_TABLE_NUM_ENTRIES, 0);\n"
                "    const std::uintptr_t base = page_table ? memory.GetFastmemBase(*page_table) : 0;\n"
                "    const u8* const mirrored = base ? Core::HorizonFastmem::ActiveArenaPages() : nullptr;\n"
                "    ctx->arena = mirrored ? reinterpret_cast<u8*>(base) : nullptr;\n"
                "    ctx->arena_pages = mirrored ? mirrored : no_arena.data();\n"
                "#endif\n"
                "}\n")


def slow_svcs(s):
    """S3-07: the hybrid's report of the system calls that keep the host busy for long (zone
    loads). On Switch, MH4G::BeforeSvc and AfterSvc (runtime/dekopon/mh4g_runtime.h) time the
    kernel's CallSVC and keep the slow ones; without --perf they do nothing. The session handle is
    read before the call, because the result replaces r0."""
    s = once(s, '#include "core/arm/dynarmic/horizon_fastmem.h"\n',
             '#include "core/arm/dynarmic/horizon_fastmem.h"\n#include "mh4g_runtime.h"\n')
    return once(s,
                "    MH4G_KERNEL_BEGIN();\n    svc_context.CallSVC(imm);\n    MH4G_KERNEL_END();\n",
                "#ifdef __SWITCH__\n"
                "    const MH4G::SvcProbe mh4g_svc = MH4G::BeforeSvc(imm, ctx->r[0]); // MH4 Genesis S3-07\n"
                "#endif\n"
                "    MH4G_KERNEL_BEGIN();\n    svc_context.CallSVC(imm);\n    MH4G_KERNEL_END();\n"
                "#ifdef __SWITCH__\n"
                "    MH4G::AfterSvc(mh4g_svc);\n"
                "#endif\n")


def fiber_cpp(s):
    s = once(s, "#else\n#include <sys/mman.h>\n",
             "#elif defined(__SWITCH__)\n#include <switch.h>\n#else\n#include <sys/mman.h>\n")
    s = once(s, "#elif defined(__ANDROID__)\n",
             "#elif defined(__ANDROID__) || defined(__SWITCH__)\n\n"
             "// Horizon (Switch) reuses this AArch64 switch; it has no mmap, so stacks come from the heap.\n")
    original = (
        "    const std::size_t page = static_cast<std::size_t>(sysconf(_SC_PAGESIZE));\n"
        "    stack_size = (stack_size + page - 1) / page * page;\n"
        "    impl->stack_size = stack_size + page;\n"
        "    // Reserve lazily; the lowest page stays inaccessible to catch stack overflows.\n"
        "    impl->stack = mmap(nullptr, impl->stack_size, PROT_READ | PROT_WRITE,\n"
        "                       MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);\n"
        "    if (impl->stack == MAP_FAILED) {\n"
        '        std::perror("mmap fiber stack");\n'
        "        std::abort();\n"
        "    }\n"
        "    mprotect(impl->stack, page, PROT_NONE);\n")
    s = once(s, original,
             "#if defined(__SWITCH__)\n"
             "    // Committed at once (Horizon has no lazy reservation); the lowest page is made\n"
             "    // inaccessible like the mmap path's guard page (G06 decision B, revised in S2-08).\n"
             "    constexpr std::size_t page = 0x1000;\n"
             "    stack_size = (stack_size + page - 1) / page * page;\n"
             "    impl->stack_size = stack_size + page;\n"
             "    impl->stack = std::aligned_alloc(page, impl->stack_size);\n"
             "    if (!impl->stack) {\n"
             '        std::fprintf(stderr, "fiber stack allocation failed\\n");\n'
             "        std::abort();\n"
             "    }\n"
             "    const Result guard = svcSetMemoryPermission(impl->stack, page, Perm_None);\n"
             "    static bool reported = false;\n"
             "    if (!reported || R_FAILED(guard)) {\n"
             '        std::printf("mh4g: fiber guard page rc=0x%x\\n", guard);\n'
             "        reported = true;\n"
             "    }\n"
             "#else\n" + original + "#endif\n", count=2)
    unmap = "    if (impl->stack) {\n        munmap(impl->stack, impl->stack_size);\n    }\n"
    return once(s, unmap,
                "    if (impl->stack) {\n"
                "#if defined(__SWITCH__)\n"
                "        svcSetMemoryPermission(impl->stack, 0x1000, Perm_Rw); // back to the heap\n"
                "        std::free(impl->stack);\n"
                "#else\n"
                "        munmap(impl->stack, impl->stack_size);\n"
                "#endif\n"
                "    }\n", count=2)


edit("arm_recomp.h", arm_recomp_h)
edit("arm_recomp.cpp", arm_recomp_cpp)
edit("fiber.cpp", fiber_cpp)
print("port sources adapted")
