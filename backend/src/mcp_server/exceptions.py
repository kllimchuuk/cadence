from core.exceptions import AppException, UnauthorizedError


class MissingCallerError(UnauthorizedError):
    def __init__(self) -> None:
        super().__init__(
            code="mcp_missing_caller",
            message="The request does not carry a valid learner id.",
        )


class McpUnavailableError(AppException):
    def __init__(self) -> None:
        super().__init__(
            code="mcp_unavailable",
            message="The tool server could not be reached or refused the request.",
        )


class McpToolError(AppException):
    def __init__(self, tool: str) -> None:
        super().__init__(
            code="mcp_tool_error",
            message=f"The tool {tool} reported an error.",
        )
