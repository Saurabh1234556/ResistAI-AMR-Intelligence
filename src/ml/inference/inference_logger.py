"""Structured logging utilities for the ResistAI ML inference engine."""

from __future__ import annotations

import json
import logging
from typing import Any


def get_inference_logger(name: str = "resistai.inference") -> logging.Logger:
    """Return a configured structured logger for inference events."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


def log_inference_event(
    logger: logging.Logger,
    event: str,
    **fields: Any,
) -> None:
    """Emit a structured JSON log line for an inference lifecycle event."""
    payload = {"event": event, **fields}
    logger.info(json.dumps(payload, default=str, sort_keys=True))
