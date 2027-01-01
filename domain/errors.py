class InvalidInputError(Exception):
    """Input can't be turned into transactions. The message is a Bahasa Indonesia reason;
    `reason_en` is the same reason in English (TD-022)."""

    def __init__(self, reason: str, reason_en: str = ""):
        super().__init__(reason)
        self.reason_en = reason_en
