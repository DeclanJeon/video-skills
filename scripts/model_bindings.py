"""Explicit DES-94 model execution bindings.

A prompt card is grammar/capability evidence, not proof of the exact key accepted
by a host. Missing rows fail closed; this module never infers one.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

BINDINGS = Path(__file__).resolve().parents[1] / "references" / "model-bindings.yaml"
STATUSES = {"unverified", "verified", "unsupported"}
_HOST_ALIASES = {
    "newtake_canvas": "newtake",
    "dreamina_canvas": "dreamina",
    "gemflow_flow": "gflow",
}


def normalize_model(value: str) -> str:
    return re.sub(r"[-.\s]+", "_", value.strip().lower())


def normalize_host(value: str) -> str:
    host = re.sub(r"[-.\s]+", "_", value.strip().lower())
    return _HOST_ALIASES.get(host, host)


def _validate(index: int, row: Any) -> dict[str, str]:
    if not isinstance(row, dict):
        raise ValueError(f"model binding #{index}: mapping required")
    out: dict[str, str] = {}
    for key in ("prompt_card", "host", "target_model", "status", "evidence"):
        value = row.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"model binding #{index}: {key} is required")
        out[key] = value.strip()
    if out["status"] not in STATUSES:
        raise ValueError(f"model binding #{index}: unknown status {out['status']}")
    if "<" in out["target_model"] or ">" in out["target_model"]:
        raise ValueError(f"model binding #{index}: placeholder target_model is forbidden")
    out["prompt_card"] = normalize_model(out["prompt_card"])
    out["host"] = normalize_host(out["host"])
    return out


def load_bindings(path: Path = BINDINGS) -> list[dict[str, str]]:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("model bindings must be a top-level list")
    rows = [_validate(i + 1, row) for i, row in enumerate(raw)]
    seen: set[tuple[str, str]] = set()
    for row in rows:
        key = (row["prompt_card"], row["host"])
        if key in seen:
            raise ValueError(f"duplicate model binding for {key[0]} on {key[1]}")
        seen.add(key)
    return rows


def resolve_binding(prompt_card: str, host: str, bindings: list[dict[str, str]] | None = None) -> dict[str, str]:
    rows = load_bindings() if bindings is None else bindings
    key = (normalize_model(prompt_card), normalize_host(host))
    for row in rows:
        if (row["prompt_card"], row["host"]) == key:
            return dict(row)
    raise KeyError(f"no explicit model binding for prompt_card={key[0]} host={key[1]}")
