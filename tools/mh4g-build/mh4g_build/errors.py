class Refusal(Exception):
    """An input or setting the tool refuses. `en` and `es` are the two texts; `code` is the exit status (2: bad input); `key`
    names the reason, for a window that says it with other words or offers a way out."""

    def __init__(self, en: str, es: str = "", code: int = 2, key: str = ""):
        super().__init__(en)
        self.en, self.es, self.code, self.key = en, es or en, code, key

    def text(self) -> str:
        return f"error: {self.en}\nerror (es): {self.es}"
