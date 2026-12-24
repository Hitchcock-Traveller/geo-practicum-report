"""Spec loading, hashing and shared helpers for the fixed report workflow."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final, NoReturn

type JsonValue = (
    str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None
)

SKILL_ROOT: Final[Path] = Path(__file__).resolve().parents[1]
SPEC_PATH: Final[Path] = SKILL_ROOT / "references" / "workflow.v1.json"
SCHEMA_NAME: Final = "geo-practicum-workflow-state"
SCHEMA_VERSION: Final = 1
EXPECTED_STAGE_COUNT: Final = 10
MIN_MERGE_SOURCES: Final = 2
RECEIPT_LIMIT: Final = 390
VALID_STATUSES: Final = frozenset({"pending", "passed", "n_a", "blocked"})
TERMINAL_STATUSES: Final = frozenset({"passed", "n_a"})
EVIDENCE_STATUSES: Final = frozenset(
    {"VERIFIED", "INFERRED", "UNKNOWN", "USER_WORDING"}
)
REVIEW_CATEGORIES: Final = ("fact", "evidence", "coverage", "density", "style")
CJK_RE: Final = re.compile(r"[\u4e00-\u9fff]")

_STAGE_KEYS: Final = (
    "id",
    "order",
    "name",
    "goal",
    "required_inputs",
    "required_outputs",
    "pass_conditions",
    "machine_checks",
    "na_condition",
    "source_basis",
)


class WorkflowError(Exception):
    """Controlled workflow failure carrying machine code and CLI exit code."""

    def __init__(
        self, code: str, detail: str, exit_code: int = 1, *, mark_blocked: bool = False
    ) -> None:
        """Initialize a typed workflow error."""
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.exit_code = exit_code
        self.mark_blocked = mark_blocked


@dataclass(frozen=True, slots=True)
class CheckContext:
    """Typed context passed to a single-stage machine check handler."""

    state: dict[str, Any]
    sid: str
    stage_def: dict[str, Any]
    required_outputs: tuple[str, ...]
    defn: dict[str, Any]


def fail(
    code: str, detail: str, exit_code: int = 1, *, mark_blocked: bool = False
) -> NoReturn:
    """Raise WorkflowError with the given code and detail."""
    raise WorkflowError(code, detail, exit_code, mark_blocked=mark_blocked)


def now_iso() -> str:
    """Return current UTC time as an ISO-8601 string."""
    return datetime.now(UTC).isoformat()


def sha256_bytes(data: bytes) -> str:
    """Return SHA-256 hex digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    """Return SHA-256 hex digest of an existing file's bytes."""
    return sha256_bytes(path.read_bytes())


def sha256_text(text: str) -> str:
    """Return SHA-256 hex digest of UTF-8 text."""
    return sha256_bytes(text.encode("utf-8"))


def norm_ws(text: str) -> str:
    """Remove all whitespace for verbatim-character comparisons."""
    return re.sub(r"\s+", "", text)


def norm_heading(text: str) -> str:
    """Normalize a heading identically to report_audit."""
    plain = re.sub(r"^#{1,6}\s*", "", text.strip())
    return re.sub(r"^[一二三四五六七八九十]+、\s*", "", plain).strip()


def cjk_count(text: str) -> int:
    """Count CJK unified ideographs."""
    return len(CJK_RE.findall(text))


def state_dir(report_dir: Path) -> Path:
    """Return the hidden state directory inside report_dir."""
    return report_dir / ".geo-report"


def state_path(report_dir: Path) -> Path:
    """Return workflow.json path for report_dir."""
    return state_dir(report_dir) / "workflow.json"


def artifacts_dir(report_dir: Path) -> Path:
    """Return directory for machine-written audit and manifest JSON files."""
    return state_dir(report_dir) / "artifacts"


def save_json_atomic(path: Path, data: dict[str, Any]) -> None:
    """Atomically write JSON without touching unrelated files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def load_json_file(path: Path, code: str = "JSON_INVALID") -> dict[str, Any]:
    """Read a JSON object from disk or fail with a clear workflow error."""
    if not path.is_file():
        fail(f"{code}_MISSING", f"file not found: {path}", 2)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        fail(f"{code}_PARSE", f"cannot parse JSON at {path}: {exc}", 2)
    if not isinstance(data, dict):
        fail(code, f"expected JSON object at {path}", 2)
    return data


def _validate_spec_stages(defn: dict[str, Any]) -> None:
    stages = defn.get("stages")
    if not isinstance(stages, list) or len(stages) != EXPECTED_STAGE_COUNT:
        fail("SPEC_INVALID", "workflow spec must define exactly ten stages", 2)
    for idx, st in enumerate(stages, start=1):
        if not isinstance(st, dict) or any(k not in st for k in _STAGE_KEYS):
            fail("SPEC_INVALID", f"stage {idx} missing required contract fields", 2)
        if st["order"] != idx or not st["goal"] or not st["pass_conditions"]:
            fail("SPEC_INVALID", f"stage order or goal invalid at position {idx}", 2)


def load_spec(path: Path | None = None) -> dict[str, Any]:
    """Load and validate workflow.v1.json as the sole stage table."""
    defn = load_json_file(path or SPEC_PATH, "SPEC_INVALID")
    if defn.get("schema_version") != SCHEMA_VERSION or not defn.get("workflow_version"):
        fail(
            "SPEC_INVALID", "unsupported schema_version or missing workflow_version", 2
        )
    _validate_spec_stages(defn)
    modes = defn.get("modes")
    if not isinstance(modes, dict) or set(modes) != {
        "DRAFT",
        "REVIEW",
        "FINALIZE",
        "MERGE",
    }:
        fail("SPEC_INVALID", "spec must define the four workflow modes", 2)
    if not isinstance(defn.get("profile_defaults"), dict):
        fail("SPEC_INVALID", "spec missing profile_defaults", 2)
    return defn


def spec_sha256(path: Path | None = None) -> str:
    """Return SHA-256 of the spec file bytes."""
    return sha256_file(path or SPEC_PATH)


def stage_ids(defn: dict[str, Any]) -> list[str]:
    """Return stage IDs in fixed execution order."""
    return [str(s["id"]) for s in defn["stages"]]


def stage_by_id(defn: dict[str, Any], stage_id: str) -> dict[str, Any]:
    """Return stage definition by ID or fail."""
    for st in defn["stages"]:
        if st["id"] == stage_id:
            return st
    fail("UNKNOWN_STAGE", f"unknown stage id: {stage_id}", 2)


def stage_id_for_check(defn: dict[str, Any], check_name: str) -> str:
    """Find the stage ID owning a unique machine_check name."""
    for st in defn["stages"]:
        if check_name in st["machine_checks"]:
            return str(st["id"])
    fail("SPEC_INVALID", f"no stage defines machine_check {check_name}", 2)


def required_outputs_for(defn: dict[str, Any], mode: str, stage_id: str) -> list[str]:
    """Return effective required output artifact keys for a mode and stage."""
    overrides = defn["modes"][mode].get("required_output_overrides", {})
    if stage_id in overrides:
        return list(overrides[stage_id])
    return list(stage_by_id(defn, stage_id)["required_outputs"])
