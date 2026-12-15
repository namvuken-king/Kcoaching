"""SHA-256 of the resolved config document. Key order does not affect the digest."""

import hashlib
import json

from tft_automation.config.schema_app import AppConfig


def config_hash(config: AppConfig) -> str:
    payload = config.model_dump(mode="json")
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
