import json
import logging
import re
import sys
from contextvars import ContextVar

request_id: ContextVar[str] = ContextVar("request_id", default="-")

SENSITIVE = re.compile(r"(?i)(bearer\s+|bk_|(?:password|secret|token)=)[^\s\"',]+")

class JsonFormatter(logging.Formatter):
    def format(self, r: logging.LogRecord) -> str:
        out = {"time": self.formatTime(r), "level": r.levelname, "logger": r.name,
               "request_id": request_id.get(), "message": r.getMessage()}
        if r.exc_info:
            out["exception"] = self.formatException(r.exc_info)
        # Redact each value before encoding, so a match can never break the JSON.
        return json.dumps({k: SENSITIVE.sub(r"\1[redacted]", v) for k, v in out.items()})

def setup_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=level, handlers=[handler], force=True)
