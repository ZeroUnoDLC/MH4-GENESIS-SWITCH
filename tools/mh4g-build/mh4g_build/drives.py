"""Windows drives: which ones can be the Switch's SD card. Windows only (ctypes); the choice itself is winpipe.eligible_targets."""
import ctypes
import string

DRIVE_REMOVABLE, DRIVE_FIXED = 2, 3


def list_drives():
    k = ctypes.windll.kernel32
    k.SetErrorMode(k.SetErrorMode(1) | 1)              # an empty card reader is a plain answer, not a Windows message box
    mask = k.GetLogicalDrives()
    out = []
    for i, letter in enumerate(string.ascii_uppercase):
        if not mask & (1 << i):
            continue
        root = f"{letter}:\\"
        kind = {DRIVE_REMOVABLE: "removable", DRIVE_FIXED: "fixed"}.get(k.GetDriveTypeW(root), "other")
        if kind == "other":                            # a network drive that is not there would hold everything up
            out.append({"letter": letter, "kind": kind, "fs": "", "free": 0, "total": 0, "label": ""})
            continue
        fs = ctypes.create_unicode_buffer(32)
        label = ctypes.create_unicode_buffer(64)
        ok = k.GetVolumeInformationW(root, label, 64, None, None, None, fs, 32)
        free = ctypes.c_ulonglong(0)
        total = ctypes.c_ulonglong(0)
        k.GetDiskFreeSpaceExW(root, ctypes.byref(free), ctypes.byref(total), None)
        out.append({"letter": letter, "kind": kind, "fs": fs.value if ok else "", "free": free.value, "total": total.value,
                    "label": label.value if ok else ""})
    return out


def free_bytes(path):
    free = ctypes.c_ulonglong(0)
    ctypes.windll.kernel32.GetDiskFreeSpaceExW(path, ctypes.byref(free), None, None)
    return free.value
