class Refusal(Exception):
    """An input or setting the tool refuses. `en` and `es` are the two texts; `code` is the exit status (2: bad input)."""

    def __init__(self, en: str, es: str = "", code: int = 2):
        super().__init__(en)
        self.en, self.es, self.code = en, es or en, code

    def text(self) -> str:
        return f"error: {self.en}\nerror (es): {self.es}"
