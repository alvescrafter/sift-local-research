import json
from datetime import UTC, datetime


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def dumps(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def loads(value: str | None, default: object = None) -> object:
    if value is None:
        return default
    return json.loads(value)
