"""How far the build is and how long is left, worked out from the lines it already prints. No clock of its own on the build side: the
window asks as often as it likes. The first figures come from one measured build (E205: 382 s, 32 jobs); as soon as a stage has
run on this PC, its real time corrects the rest."""
import re
import time

STAGES = ("check", "data", "translate", "compile", "link", "copy", "textures")
_STEPS = (("inputs", "check"), ("version", "check"), ("the game folder", "data"), ("the game's C", "translate"),
          ("the PICA programs", "translate"), ("the game's code for the console", "compile"), ("the NRO", "link"),
          ("writing the result", "copy"), ("the HD textures", "textures"))
_SECONDS = {"check": 7, "data": 12, "translate": 154, "link": 9, "copy": 120, "textures": 150}
_COMPILE_CPU = 4200                       # seconds of one job for the whole of the game's C
_ANALYSED = 0.48                          # the part of the translation that the "analysed n/m" lines cover
_TEXTURE_COPY = 60


def stage_of(line):
    if line.startswith("== "):
        for start, stage in _STEPS:
            if line[3:].startswith(start):
                return stage
    return None


class Tracker:
    def __init__(self, game=True, textures=False, jobs=8, clock=time.monotonic):
        self.stages = [s for s in STAGES if (textures if s == "textures" else game)]
        self._clock = clock
        self._expect = dict(_SECONDS, compile=_COMPILE_CPU / max(1, jobs))
        self._start = self._stage_start = clock()
        self.stage = self.stages[0]
        self._part = 0.0                  # how much of the stage its own lines say is done
        self._part_time = 0.0             # the stage's age when they said it
        self._left = None                 # the converter's own estimate, and when it gave it
        self._speed = 1.0
        self._shown = 0.0
        self.finished = False

    def feed(self, line):
        stage = stage_of(line)
        if stage in self.stages:
            if stage != self.stage:
                self._close()
                self.stage, self._stage_start, self._part, self._part_time = stage, self._clock(), 0.0, 0.0
            m = re.search(r"\((\d+) jobs", line)
            if m:                                                     # what the build chose for this PC's memory
                self._expect["compile"] = _COMPILE_CPU / int(m[1])
            return
        m = re.match(r"\s+analysed (\d+)/(\d+)", line)
        if m and self.stage == "translate":
            return self._say(_ANALYSED * int(m[1]) / int(m[2]))
        m = re.match(r"\s+compiled (\d+)/(\d+)", line)
        if m and self.stage == "compile":
            return self._say(int(m[1]) / int(m[2]))
        m = re.match(r"\s+copied (.+) (\d+)/(\d+) MB", line)
        if m and self.stage in ("copy", "textures"):
            done = int(m[2]) / max(1, int(m[3]))
            return self._say(done * 0.8 if self.stage == "copy" else 0.85 + 0.12 * done)
        m = re.match(r"hdpack: (\d+)/(\d+) textures", line)
        if m and self.stage == "textures":
            left = re.search(r"about (\d+) s left", line)
            self._left = (int(left[1]), self._clock()) if left else (0, self._clock())
            return self._say(0.85 * int(m[1]) / int(m[2]))

    def _say(self, part):
        self._part, self._part_time = max(self._part, part), self._clock() - self._stage_start

    def _close(self):
        """The stage is over: a long one says how this PC compares with the one that was measured."""
        took = self._clock() - self._stage_start
        if self.stage in ("translate", "compile") and took > 5:
            self._speed = took / self._expect[self.stage]

    def done(self):
        return self.stages if self.finished else self.stages[:self.stages.index(self.stage)]

    def _stage_left(self):
        age = self._clock() - self._stage_start
        if self.stage == "textures" and self._left:
            return max(0.0, self._left[0] - (self._clock() - self._left[1])) + _TEXTURE_COPY * (1 - max(0.0, self._part - 0.85) / 0.15)
        if self._part >= 0.05:                                        # measured on this PC, in this stage
            total = self._part_time / self._part
        else:
            total = self._expect[self.stage] * self._speed
        return max(total - age, 0.04 * total)                         # late: a little is always left

    def seconds_left(self):
        if self.finished:
            return 0.0
        after = self.stages[self.stages.index(self.stage) + 1:]
        speed = self._speed
        if self.stage == "translate" and self._part >= 0.05:
            speed = self._part_time / self._part / self._expect["translate"]
        # the card's own speed has nothing to do with the processor's
        return self._stage_left() + sum(self._expect[s] * (1.0 if s == "copy" else speed) for s in after)

    def fraction(self):
        if self.finished:
            return 1.0
        spent = self._clock() - self._start
        self._shown = max(self._shown, min(0.99, spent / max(spent + self.seconds_left(), 0.001)))
        return self._shown

    def finish(self):
        self.finished = True


def words(seconds, lang):
    m = round(seconds / 60)
    es = lang == "es"
    if seconds < 45:
        return "menos de un minuto" if es else "less than a minute"
    if m <= 1:
        return "alrededor de 1 minuto" if es else "about 1 minute"
    if m > 60:
        return "más de una hora" if es else "more than an hour"
    if m > 10:
        m = 5 * round(m / 5)
    return f"unos {m} minutos" if es else f"about {m} minutes"
