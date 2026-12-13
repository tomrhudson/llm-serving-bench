"""Capture a small allowlist of reproducibility fields without host details."""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
from pathlib import Path


def harness_revision() -> str | None:
    root = Path(__file__).resolve().parents[1]
    if not (root / ".git").exists():
        return None
    try:
        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=root, stderr=subprocess.DEVNULL, text=True, timeout=5
            ).strip()

        sha = git("rev-parse", "HEAD")
        dirty = git("status", "--porcelain", "--", "llm_serving_bench", "scripts")
        return sha + ("-dirty" if dirty else "")
    except (OSError, subprocess.SubprocessError):
        return None


def _revision(value):
    if not re.fullmatch(r"[0-9a-f]{7,40}", value):
        raise argparse.ArgumentTypeError("expected a hexadecimal checkpoint revision")
    return value


def _digest(value):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise argparse.ArgumentTypeError("expected a sha256 image digest")
    return value


def add_arguments(parser):
    parser.add_argument("--checkpoint-revision", type=_revision, help="Verified served checkpoint SHA")
    parser.add_argument("--runtime-image-digest", type=_digest, help="Verified inference image digest")


def model_pins(args, model):
    evidence = {}
    for key, validate in (("checkpoint_revision", _revision), ("runtime_image_digest", _digest)):
        supplied = getattr(args, key, None)
        try:
            reported = validate(str(model.get(key, "")))
        except argparse.ArgumentTypeError:
            reported = None
        if supplied and reported and supplied != reported:
            raise ValueError(f"endpoint and operator disagree on {key}")
        evidence[key] = reported or supplied
        evidence[key + "_source"] = "endpoint" if reported else "operator" if supplied else None
    return evidence


def capture(args, suite_bytes, model):
    return {
        "harness_revision": harness_revision(),
        "suite_sha256": hashlib.sha256(suite_bytes).hexdigest(),
        **model_pins(args, model),
    }
