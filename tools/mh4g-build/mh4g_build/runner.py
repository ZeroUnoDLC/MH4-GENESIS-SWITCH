"""Child programs of the Windows build (the compiler, the linker, the texture converter): no console window of their own, a priority
below the player's other programs, and one stop() that ends them all."""
import os
import subprocess
import threading

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_FLAGS = _NO_WINDOW | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)


class Cancelled(BaseException):
    """The player stopped the build. Not an Exception: the code that turns a tool's failure into a message must not take it."""


class Runner:
    def __init__(self):
        self._lock = threading.Lock()
        self._live = set()
        self.stopped = False
        self.temp = None        # the folder of their temporary files: a stopped compiler leaves the game's code in it, so it must be one we delete

    def run(self, cmd, env=None, on_line=None):
        """(exit status, output). The output holds both streams; `on_line` gets each line as it is printed."""
        if self.temp:
            os.makedirs(self.temp, exist_ok=True)
            env = dict(os.environ if env is None else env, TMP=self.temp, TEMP=self.temp)
        with self._lock:
            if self.stopped:
                raise Cancelled()
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                                 creationflags=_FLAGS, text=True, encoding="utf-8", errors="replace")
            self._live.add(p)
        out = []
        try:
            for line in p.stdout:
                out.append(line)
                if on_line:
                    on_line(line.rstrip("\r\n"))
            p.wait()
        except BaseException:
            self._kill([p])
            raise
        finally:
            p.stdout.close()
            with self._lock:
                self._live.discard(p)
        if self.stopped:
            raise Cancelled()
        return p.returncode, "".join(out)

    def stop(self):
        with self._lock:
            self.stopped = True
            live = [p for p in self._live if p.poll() is None]
        self._kill(live)

    @staticmethod
    def _kill(procs):
        """Ends the programs and the ones they started: gcc is a driver, the work is in its child cc1."""
        procs = [p for p in procs if p.poll() is None]
        for i in range(0, len(procs), 40):
            cmd = ["taskkill", "/F", "/T"]
            for p in procs[i:i + 40]:
                cmd += ["/PID", str(p.pid)]
            try:
                subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, creationflags=_NO_WINDOW)
            except OSError:
                pass
        for p in procs:
            if p.poll() is None:
                p.kill()
