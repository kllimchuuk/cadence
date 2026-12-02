from core.exceptions import UnauthorizedError


class MissingCallerError(UnauthorizedError):
    def __init__(self) -> None:
        super().__init__(
            code="mcp_missing_caller",
            message="The request does not carry a valid learner id.",
        )
