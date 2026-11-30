"""The `{"error": {"code", "message"}}` envelope and the v1.1 error codes (TDD §5)."""

from fastapi import Request
from fastapi.responses import JSONResponse

ERRORS: dict[str, tuple[int, str]] = {
    "invalid_file_type": (415, "The resume must be a PDF or DOCX file."),
    "file_too_large": (413, "The resume must be 5 MB or smaller."),
    "jd_too_short": (422, "The job description needs at least 200 characters."),
    "invalid_level": (422, "Choose a level: intern, sde1 or sde2."),
    "invalid_event": (422, "The event is missing fields or has invalid values."),
    "audio_too_large": (413, "The answer recording is too large (max 3 minutes, 5 MB)."),
    "active_session_exists": (409, "You already have an interview in progress."),
    "invalid_state": (409, "That action is not possible at this point of the interview."),
    "session_expired": (410, "This interview expired after 10 minutes without activity."),
    "session_not_found": (404, "This interview or report does not exist or was deleted."),
    "quota_exhausted": (
        429,
        "Today's free interviews are used up, try again after 05:30 IST.",
    ),
    "ip_daily_limit": (429, "You have used today's free interview from this network."),
    "provider_unavailable": (503, "The AI service is unavailable right now. Please try again."),
    "internal_error": (500, "Something went wrong on our side."),
}
# Session failure codes (status `failed`, no HTTP status of their own).
FAILURE_MESSAGES = {
    "resume_unreadable": "We could not read text from this resume. Try another PDF or DOCX.",
    "unsupported_role": "Intvia is built for software engineering roles.",
    "provider_unavailable": ERRORS["provider_unavailable"][1],
    "session_expired": ERRORS["session_expired"][1],
}


class ApiError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code
        self.status, self.message = ERRORS[code]


def envelope(code: str, status: int | None = None) -> JSONResponse:
    http, message = ERRORS[code]
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status or http)


async def api_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)
    return envelope(exc.code)
