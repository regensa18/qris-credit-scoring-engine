from domain.errors import InvalidInputError
from domain.models import MerchantProfile, SourceFile, Transaction


class MultiFileInput:
    """One merchant's transactions from one or more exports, e.g. one per payment app (TD-024).

    Wraps an input port that reads a single file. The transactions are only put together here: the
    validator then checks the whole set, so a payment that is in two files is found by its RRN.
    `sources` describes the files after `parse`; create one instance per request.
    """

    def __init__(self, inner):
        self._inner = inner
        self.sources: list[SourceFile] = []

    def parse(self, source: list[tuple[str, object]]) -> tuple[list[Transaction], MerchantProfile]:
        """`source` is a list of (file name, readable) pairs."""
        self.sources = []
        transactions: list[Transaction] = []
        profile = None
        for name, content in source:
            try:
                rows, file_profile = self._inner.parse(content)
            except InvalidInputError as e:
                if len(source) == 1:
                    raise
                raise InvalidInputError(f"File {name}: {e}", f"File {name}: {e.reason_en}") from None
            if profile and file_profile.merchant_id != profile.merchant_id:
                raise InvalidInputError(
                    f"File-file ini bukan milik usaha yang sama: {profile.merchant_id} dan {file_profile.merchant_id}.",
                    f"These files belong to different merchants: {profile.merchant_id} and {file_profile.merchant_id}.",
                )
            profile = profile or file_profile
            transactions += rows
            dates = [t.transaction_date for t in rows]
            self.sources.append(SourceFile(name, len(rows), min(dates), max(dates)))
        return transactions, profile
