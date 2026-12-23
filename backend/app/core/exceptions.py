"""Application errors, each mapped to one HTTP status and a safe public message."""


class AppError(Exception):
    status_code = 500
    code = "internal_error"
    message = "Something went wrong. Please try again."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.message
        super().__init__(self.message)


class AuthenticationError(AppError):
    status_code = 401
    code = "not_authenticated"
    message = "Please sign in to continue."


class PermissionDeniedError(AppError):
    status_code = 403
    code = "permission_denied"
    message = "You don't have access to this resource."


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    message = "The requested item was not found."


class ConfirmationRequiredError(AppError):
    status_code = 409
    code = "confirmation_required"
    message = "Ticket creation needs explicit confirmation."


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"
    message = "Too many requests. Please wait a moment and try again."


class LLMError(AppError):
    status_code = 503
    code = "llm_unavailable"
    message = "The AI service is temporarily unavailable. Please try again shortly."


class LLMTimeoutError(LLMError):
    code = "llm_timeout"
    message = "The AI service took too long to respond. Please try again."


class LLMRefusalError(LLMError):
    code = "llm_refused"


class ToolError(AppError):
    """An MCP tool ran and reported a failure (bad arguments, not found, not allowed)."""

    status_code = 400
    code = "tool_error"


class ToolUnavailableError(AppError):
    status_code = 503
    code = "employee_service_unavailable"
    message = "Employee services are temporarily unavailable. Please try again shortly."
