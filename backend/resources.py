"""Best-effort RSS samples for a single isolated worker. No extra dependencies."""

import os
from pathlib import Path
import sys


def rss(pid):
    if sys.platform.startswith("linux"):
        fields = Path(f"/proc/{pid}/statm").read_text().split()
        return int(fields[1]) * os.sysconf("SC_PAGE_SIZE")
    if sys.platform == "win32":
        import ctypes as c
        from ctypes import wintypes as w

        class Counters(c.Structure):
            _fields_ = [("cb", w.DWORD), ("faults", w.DWORD), ("peak", c.c_size_t),
                        ("current", c.c_size_t), ("remaining", c.c_size_t * 6)]

        kernel = c.windll.kernel32
        kernel.OpenProcess.restype = w.HANDLE
        handle = kernel.OpenProcess(0x1000 | 0x0010, False, pid)
        if handle:
            memory = Counters()
            try:
                if c.windll.psapi.GetProcessMemoryInfo(w.HANDLE(handle), c.byref(memory), c.sizeof(memory)):
                    return memory.current
            finally:
                kernel.CloseHandle(w.HANDLE(handle))
    return None


def sample(peaks, pid):
    # The sum may count shared pages twice. Cgroup usage can include file cache.
    try:
        parent, worker = rss(os.getpid()), rss(pid)
        if parent and worker:
            for key, amount in (("parent", parent), ("worker", worker), ("combined", parent + worker)):
                name = key + "_sampled_peak_rss_mib"
                peaks[name] = max(peaks.get(name, 0), round(amount / 2**20, 3))
        if sys.platform.startswith("linux"):
            usage = int(Path("/sys/fs/cgroup/memory.current").read_text())
            key = "cgroup_sampled_peak_mib"
            peaks[key] = max(peaks.get(key, 0), round(usage / 2**20, 3))
    except (OSError, ValueError, IndexError, AttributeError):
        # A worker can exit mid-sample and some hosts hide process counters.
        pass
