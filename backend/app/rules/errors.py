"""The one error type game rules raise.

`code` is a stable machine-readable string the Godot client can switch on.
`message` is human-readable. `http_status` lets the API layer map it to a
response without the rules knowing anything about HTTP semantics beyond a number.
"""


class RuleViolation(Exception):
    def __init__(self, code: str, message: str, details: dict | None = None, http_status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}
        self.http_status = http_status
