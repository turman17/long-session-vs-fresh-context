"""Errors raised by invoicer.

Every error is an InvoiceError with a dotted code: "<area>.<reason>",
for example "money.bad_amount" or "numbering.bad_prefix". The billing API
maps codes to HTTP responses, so codes are part of the public contract.
"""


class InvoiceError(Exception):
    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}" if detail else code)
