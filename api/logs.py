"""Allow-list logging (TDD §11, NFR-07): one JSON line per event, only known safe fields.

Resume or JD text, transcripts, questions, key points, audio, body metrics and raw IPs are
never logged: any field not on the allow-list is dropped, whatever the caller passes.
"""

import json
import logging
from typing import Any

SAFE_FIELDS = frozenset(
    {
        "session_id", "route", "status", "duration_ms", "move", "kind", "difficulty", "rung",
        "topic_index", "stt_ms", "analyze_ms", "write_ms", "tts_ms", "total_ms",
        "llm_default_used", "stt_fallback", "tts_fallback", "phase", "seconds", "day", "node",
        "units", "neurons", "remaining", "from_status", "to_status", "error_code",
        "sessions_expired", "reports_deleted", "error_count",
    }
)  # fmt: skip
_STANDARD = set(vars(logging.makeLogRecord({})))


class AllowListFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        extra = {k: v for k, v in vars(record).items() if k not in _STANDARD and k in SAFE_FIELDS}
        # The message is an event name ("request", "turn"...), never free text with content.
        event = record.msg if isinstance(record.msg, str) and record.msg.isidentifier() else "log"
        line = {"event": event, "level": record.levelname, "logger": record.name, **extra}
        return json.dumps(line, default=str)


def setup(level: str = "INFO") -> logging.StreamHandler[Any]:
    handler = logging.StreamHandler()
    handler.setFormatter(AllowListFormatter())
    root = logging.getLogger("intvia")
    root.handlers = [handler]
    root.setLevel(level)
    root.propagate = False
    api_log = logging.getLogger("api")
    api_log.handlers = [handler]
    api_log.setLevel(level)
    api_log.propagate = False
    return handler
