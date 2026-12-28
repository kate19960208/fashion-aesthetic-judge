#!/usr/bin/env python3
"""
Asian Fashion Aesthetic Judge V3.2 — Deterministic Evaluator & Release Hygiene/ZIP Auditor.
Zero third-party dependencies (Python 3.9+ stdlib only).

Supports:
1. Legacy 1.x women-only datasets (version in {"1.0", "1.0-demo", "1.1"}, R01-R18)
2. Strict V3 dual-gender datasets (version in {"3.0", "3.0-demo", "3.1"}, women R01-R20 & men M01-M20)
   with full 14-item exact integer recomputation: floor((200*S + D) / (2*D)),
   root-cause deduplication / same-code multi-root support, critical_region_cropped check,
   evaluable vs degradation separation, per-branch reporting, and --strict-gate exit codes.
3. Worktree publish-hygiene audit (--check-hygiene <dir>) and exact-manifest ZIP audit (--check-zip <zip>),
   runnable independently or together without short-circuiting.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

LEGACY_VERSIONS = {"1.0", "1.0-demo", "1.1"}
V3_VERSIONS = {"3.0", "3.0-demo", "3.1"}
ALL_SUPPORTED_VERSIONS = LEGACY_VERSIONS | V3_VERSIONS

VALID_SCENES = {"office", "date", "casual", "relaxed"}
VALID_STYLE_GOALS = {
    "auto_default",
    "smart_casual",
    "city_boy",
    "amekaji_vintage",
    "street",
    "minimal",
    "feminine_soft",
}
VALID_DRESS_CODES = {"none", "formal_business", "ceremony"}
VALID_VERDICTS = {"pass", "fail"}
VALID_ASSESSMENT_STATUSES = {"final", "provisional", "insufficient"}
VALID_HIGHLIGHT_STATUSES = {"present", "absent", "unknown"}
VALID_ITEM_STATUSES = {"applicable", "not_applicable", "unknown"}
VALID_CARD_COLORS = {"red", "yellow", "green", "none"}

BRANCH_BODY_TYPES = {
    "women": {"A", "H", "O", "Y", "X", "unknown"},
    "men": {"T", "V", "H", "O", "A", "unknown"},
}
LEGACY_WOMEN_BODY_TYPES = {"A", "H", "O", "Y", "X"}

BRANCH_HEIGHT_BUCKETS = {
    "women": {"petite_under_158", "avg_158_166", "tall_over_166"},
    "men": {"petite_under_170", "avg_170_177", "tall_over_177"},
}

LEGACY_REDLINES = {f"R{i:02d}" for i in range(1, 19)}
WOMEN_REDLINES = {f"R{i:02d}" for i in range(1, 21)}
MEN_REDLINES = {f"M{i:02d}" for i in range(1, 21)}
BRANCH_REDLINES = {"women": WOMEN_REDLINES, "men": MEN_REDLINES}

CANONICAL_ITEM_WEIGHTS: dict[str, int] = {
    "p1_vertical_proportion": 12,
    "p1_length_breakpoints": 10,
    "p1_body_fit_match": 13,
    "p2_silhouette_balance": 10,
    "p2_visual_highlight": 7,
    "p2_tailoring_quality": 8,
    "p2_scene_footwear_fit": 3,
    "p2_hat_fit_head_shoulder": 2,
    "p2_bag_body_scale": 1,
    "p2_accessory_color_material": 2,
    "p2_accessory_hierarchy_function": 2,
    "p3_color_count_ratio": 10,
    "p3_value_echo_harmony": 10,
    "p3_collar_skin_match": 10,
}

CRITICAL_VISIBILITY_ITEMS = {
    "p1_vertical_proportion",
    "p1_length_breakpoints",
    "p1_body_fit_match",
    "p2_silhouette_balance",
    "p2_tailoring_quality",
    "p2_scene_footwear_fit",
    "p2_hat_fit_head_shoulder",
    "p2_bag_body_scale",
}

LOCAL_ONLY_DIRS = (
    "evals/local_images",
    "evals/results",
    "references/visual_anchors_local",
    "profiles",
    "feedback",
)

# Exact 43-file release manifest (zero wildcards — verified identically by build_release_zip.py & --check-zip)
RELEASE_ALLOWLIST: tuple[str, ...] = (
    ".github/ISSUE_TEMPLATE/tester-feedback.yml",
    ".gitignore",
    "LICENSE",
    "README.md",
    "SKILL.md",
    "docs/.nojekyll",
    "docs/index.html",
    "evals/benchmark-protocol.md",
    "evals/build_release_zip.py",
    "evals/dataset-schema.json",
    "evals/local_images/.gitkeep",
    "evals/results/.gitkeep",
    "evals/sample_demo/baseline_raw_ai.sample.json",
    "evals/sample_demo/dataset.sample.json",
    "evals/sample_demo/skill_judge.sample.json",
    "evals/sample_demo/v3_men_baseline.sample.json",
    "evals/sample_demo/v3_men_dataset.sample.json",
    "evals/sample_demo/v3_men_skill.sample.json",
    "evals/sample_demo/v3_women_baseline.sample.json",
    "evals/sample_demo/v3_women_dataset.sample.json",
    "evals/sample_demo/v3_women_skill.sample.json",
    "evals/score_eval.py",
    "feedback/.gitkeep",
    "profiles/.gitkeep",
    "references/01-redlines-and-rubric.md",
    "references/02-body-types-and-bones.md",
    "references/03-asian-color-standards.md",
    "references/04-pairing-and-tweaks.md",
    "references/05-scene-templates.md",
    "references/06-visual-anchors-schema.md",
    "references/common/hats-and-accessories.md",
    "references/men/01-redlines-and-rubric.md",
    "references/men/02-body-types-and-bones.md",
    "references/men/03-asian-color-standards.md",
    "references/men/04-pairing-and-tweaks.md",
    "references/men/05-scene-templates.md",
    "references/visual_anchors_local/.gitkeep",
    "templates/quick-men.md",
    "templates/quick-single-file-prompt.md",
    "templates/quick-women.md",
    "templates/social-audit-card.html",
    "templates/tester-feedback-questionnaire.md",
    "templates/wechat-brief.md",
)

DISALLOWED_PUBLISH_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic", ".avif", ".tif", ".tiff",
    ".pdf", ".svg", ".mp4", ".mov", ".avi", ".mkv", ".psd",
}
TEXT_SCAN_EXTS = {".md", ".py", ".json", ".html", ".htm", ".js", ".css", ".yml", ".yaml", ".txt"}

# Constructed dynamically so this script does not self-false-positive during content scans
BASE64_IMG_RE = re.compile("data:" + "image/[a-zA-Z0-9.+-]+;base64,", re.IGNORECASE)
HOST_ABS_PATH_RE = re.compile(
    r"(?:" + r"[A-Za-z]:\\(?:Users|CodexSkills|KnowledgeBase|KBase|GitHub|Desktop|Documents)"
    + r"|/Users/[A-Za-z0-9._-]+/"
    + r"|/home/[A-Za-z0-9._-]+/"
    + r")",
    re.IGNORECASE,
)


def configure_stdout_utf8() -> bool:
    """Prevent Windows GBK console crashes on Unicode symbols."""
    enc = getattr(sys.stdout, "encoding", None) or ""
    if enc.lower().replace("-", "") == "utf8":
        return True
    reconf = getattr(sys.stdout, "reconfigure", None)
    if callable(reconf):
        try:
            reconf(encoding="utf-8", errors="replace")
            return True
        except Exception:
            return False
    return False


def is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def is_finite_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise ValueError(f"Failed to read/parse JSON {path}: {exc}") from exc


def pct(num: int, den: int) -> float | None:
    if den <= 0:
        return None
    return round(num / den * 100.0, 1)


def fmt_pct(val: float | None) -> str:
    return "N/A" if val is None else f"{val}%"


def compute_v3_audit(record: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    """
    Deterministic V3.2 math & cross-field consistency engine.
    Exact integer formula identical to templates/social-audit-card.html:
      rescaled = (200 * S + D) // (2 * D)
    """
    errors: list[str] = []
    branch = record.get("branch")
    if branch not in ("women", "men"):
        return None, [f"invalid branch={branch!r} (must be 'women' or 'men')"]

    highlight_status = record.get("highlight_status")
    if highlight_status not in VALID_HIGHLIGHT_STATUSES:
        errors.append(f"invalid highlight_status={highlight_status!r}")

    cropped = record.get("critical_region_cropped")
    if not isinstance(cropped, bool):
        errors.append(f"critical_region_cropped must be bool, got {cropped!r}")

    items = record.get("items")
    if not isinstance(items, dict):
        return None, errors + ["items must be an object with exactly 14 canonical keys"]

    expected_keys = set(CANONICAL_ITEM_WEIGHTS.keys())
    actual_keys = set(items.keys())
    if actual_keys != expected_keys:
        missing = sorted(expected_keys - actual_keys)
        extra = sorted(actual_keys - expected_keys)
        errors.append(f"items key mismatch: missing={missing}, extra={extra}")

    S = 0
    D = 0
    has_critical_unknown = False
    for item_id, weight in CANONICAL_ITEM_WEIGHTS.items():
        if item_id not in items:
            continue
        entry = items[item_id]
        if not isinstance(entry, dict):
            errors.append(f"item {item_id} must be an object")
            continue
        st = entry.get("status")
        sc = entry.get("score")
        if st not in VALID_ITEM_STATUSES:
            errors.append(f"item {item_id} invalid status={st!r}")
            continue
        if st == "applicable":
            if not is_strict_int(sc) or sc < 0 or sc > weight:
                errors.append(f"item {item_id} applicable score must be int in 0..{weight}, got {sc!r}")
                continue
            S += sc
            D += weight
        else:
            if sc is not None:
                errors.append(f"item {item_id} with status={st} must have score=null, got {sc!r}")
            if st == "unknown" and item_id in CRITICAL_VISIBILITY_ITEMS:
                has_critical_unknown = True

    roots = record.get("roots")
    if not isinstance(roots, list):
        return None, errors + ["roots must be a list"]

    valid_codes = BRANCH_REDLINES[branch]
    seen_root_ids: set[str] = set()
    primary_codes: set[str] = set()
    cross_gender_violations = 0
    for idx, root in enumerate(roots):
        if not isinstance(root, dict):
            errors.append(f"roots[{idx}] must be an object")
            continue
        rid = root.get("root_id")
        if not isinstance(rid, str) or not rid.strip():
            errors.append(f"roots[{idx}] missing non-empty string root_id")
        elif rid in seen_root_ids:
            errors.append(f"duplicate root_id={rid!r}")
        else:
            seen_root_ids.add(rid)

        ev = root.get("evidence")
        if not isinstance(ev, str) or not ev.strip():
            errors.append(f"roots[{idx}] missing non-empty evidence")

        pr = root.get("primary_redline")
        if not isinstance(pr, str) or pr not in valid_codes:
            errors.append(f"roots[{idx}] invalid or cross-branch primary_redline={pr!r} for branch={branch}")
            cross_gender_violations += 1
        else:
            primary_codes.add(pr)

        stags = root.get("secondary_tags", [])
        if not isinstance(stags, list):
            errors.append(f"roots[{idx}] secondary_tags must be a list")
        else:
            seen_tags: set[str] = set()
            for tag in stags:
                if not isinstance(tag, str) or tag not in valid_codes:
                    errors.append(f"roots[{idx}] invalid/cross-branch secondary_tag={tag!r}")
                    cross_gender_violations += 1
                elif tag == pr:
                    errors.append(f"roots[{idx}] secondary_tags cannot contain primary_redline {pr!r}")
                elif tag in seen_tags:
                    errors.append(f"roots[{idx}] duplicate secondary_tag={tag!r}")
                else:
                    seen_tags.add(tag)

        ci = root.get("charged_item")
        if ci not in CANONICAL_ITEM_WEIGHTS:
            errors.append(f"roots[{idx}] invalid charged_item={ci!r}")
        else:
            target = items.get(ci)
            if not isinstance(target, dict) or target.get("status") != "applicable":
                errors.append(f"roots[{idx}] charged_item {ci!r} must have status='applicable'")
            else:
                tsc = target.get("score")
                if is_strict_int(tsc) and tsc >= CANONICAL_ITEM_WEIGHTS[ci]:
                    errors.append(f"roots[{idx}] charged_item {ci!r} must have actual deduction (<{CANONICAL_ITEM_WEIGHTS[ci]})")

    if errors:
        return {"cross_gender_violations": cross_gender_violations}, errors

    triggered_redlines = sorted(primary_codes)
    root_count = len(roots)

    if D < 60:
        return {
            "S": S,
            "D": D,
            "root_count": root_count,
            "triggered_redlines": triggered_redlines,
            "rescaled_score": None,
            "applied_cap": None,
            "final_score": None,
            "card_color": "none",
            "assessment_status": "insufficient",
            "verdict": None,
            "cross_gender_violations": 0,
        }, []

    rescaled_score = (200 * S + D) // (2 * D)
    if root_count >= 2:
        applied_cap = 62
    elif root_count == 1:
        applied_cap = 70
    elif highlight_status == "absent":
        applied_cap = 79
    else:
        applied_cap = 100

    final_score = min(rescaled_score, applied_cap)
    if root_count > 0 or final_score <= 74:
        card_color = "red"
    elif final_score <= 79:
        card_color = "yellow"
    else:
        card_color = "green"

    assessment_status = "provisional" if (has_critical_unknown or cropped) else "final"
    verdict = ("pass" if card_color == "green" else "fail") if assessment_status == "final" else None

    return {
        "S": S,
        "D": D,
        "root_count": root_count,
        "triggered_redlines": triggered_redlines,
        "rescaled_score": rescaled_score,
        "applied_cap": applied_cap,
        "final_score": final_score,
        "card_color": card_color,
        "assessment_status": assessment_status,
        "verdict": verdict,
        "cross_gender_violations": 0,
    }, []


def validate_dataset(data: Any) -> tuple[str, bool, list[dict[str, Any]]]:
    """Validate dataset strictly according to version whitelist (legacy 1.x vs V3)."""
    if not isinstance(data, dict):
        raise ValueError("Dataset root must be a JSON object.")
    version = data.get("version")
    if not isinstance(version, str) or version not in ALL_SUPPORTED_VERSIONS:
        raise ValueError(
            f"Unsupported dataset version={version!r}. Allowed: {sorted(ALL_SUPPORTED_VERSIONS)}"
        )
    is_v3 = version in V3_VERSIONS

    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Dataset must contain a non-empty 'cases' list.")

    seen_ids: set[str] = set()
    normalized: list[dict[str, Any]] = []

    for idx, raw in enumerate(cases):
        if not isinstance(raw, dict):
            raise ValueError(f"Dataset case[{idx}] must be an object.")
        cid = raw.get("id")
        if not isinstance(cid, str) or not cid.strip():
            raise ValueError(f"Dataset case[{idx}] missing valid 'id'.")
        if cid in seen_ids:
            raise ValueError(f"Duplicate dataset case id: {cid}")
        seen_ids.add(cid)

        # Gender resolution: strict in V3; women-default only in legacy 1.x when key omitted
        if is_v3:
            if "gender" not in raw:
                raise ValueError(f"V3 dataset case {cid} missing required 'gender'.")
            gender = raw["gender"]
            if gender not in ("women", "men"):
                raise ValueError(f"V3 dataset case {cid} invalid gender={gender!r}.")
        else:
            if "gender" in raw:
                if raw["gender"] != "women":
                    raise ValueError(f"Legacy 1.x dataset case {cid} invalid gender={raw['gender']!r}.")
                gender = "women"
            else:
                gender = "women"

        # Case type
        if is_v3:
            if "case_type" not in raw or raw["case_type"] not in ("evaluable", "degradation"):
                raise ValueError(f"V3 dataset case {cid} missing/invalid case_type={raw.get('case_type')!r}.")
            case_type = raw["case_type"]
        else:
            case_type = raw.get("case_type", "evaluable")
            if case_type != "evaluable":
                raise ValueError(f"Legacy 1.x dataset case {cid} only supports case_type='evaluable'.")

        scene = raw.get("scene")
        if scene not in VALID_SCENES:
            raise ValueError(f"Case {cid} invalid scene={scene!r}")

        if "style_goal" in raw and raw["style_goal"] not in VALID_STYLE_GOALS:
            raise ValueError(f"Case {cid} invalid style_goal={raw['style_goal']!r}")
        if "dress_code" in raw and raw["dress_code"] not in VALID_DRESS_CODES:
            raise ValueError(f"Case {cid} invalid dress_code={raw['dress_code']!r}")

        bt = raw.get("body_type")
        valid_bt = BRANCH_BODY_TYPES[gender] if is_v3 else LEGACY_WOMEN_BODY_TYPES
        if bt not in valid_bt:
            raise ValueError(f"Case {cid} invalid body_type={bt!r} for gender={gender}")

        if "height_bucket" in raw:
            hb = raw["height_bucket"]
            if hb not in BRANCH_HEIGHT_BUCKETS[gender]:
                raise ValueError(f"Case {cid} invalid height_bucket={hb!r} for gender={gender} (null disallowed)")

        if "is_hat_accessory_case" in raw and not isinstance(raw["is_hat_accessory_case"], bool):
            raise ValueError(f"Case {cid} is_hat_accessory_case must be bool")

        valid_rl = BRANCH_REDLINES[gender] if is_v3 else LEGACY_REDLINES
        exp_rl = raw.get("expected_redlines", [])
        if not isinstance(exp_rl, list):
            raise ValueError(f"Case {cid} expected_redlines must be a list")
        if len(set(exp_rl)) != len(exp_rl):
            raise ValueError(f"Case {cid} expected_redlines contains duplicates: {exp_rl}")
        for code in exp_rl:
            if not isinstance(code, str) or code not in valid_rl:
                raise ValueError(f"Case {cid} invalid expected_redline={code!r} for gender={gender}")

        exp_verdict = raw.get("expected_verdict")
        exp_status = raw.get("expected_assessment_status")
        if case_type == "evaluable":
            if exp_verdict not in VALID_VERDICTS:
                raise ValueError(f"Evaluable case {cid} missing/invalid expected_verdict={exp_verdict!r}")
            if exp_verdict == "pass" and exp_rl:
                raise ValueError(f"Contradictory case {cid}: expected_verdict='pass' with expected_redlines={exp_rl}")
        else:
            if exp_status not in ("provisional", "insufficient"):
                raise ValueError(
                    f"Degradation case {cid} must specify expected_assessment_status in ('provisional','insufficient')"
                )

        c = dict(raw)
        c["gender"] = gender
        c["case_type"] = case_type
        c["expected_redlines"] = exp_rl
        normalized.append(c)

    return version, is_v3, normalized


def load_predictions(path: Path, dataset_ids: set[str], label: str) -> dict[str, dict[str, Any]]:
    raw = load_json(path)
    if isinstance(raw, dict) and isinstance(raw.get("predictions"), list):
        items_list = raw["predictions"]
    elif isinstance(raw, list):
        items_list = raw
    else:
        raise ValueError(f"{label} predictions must be a JSON array or an object with a 'predictions' array.")
    indexed: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(items_list):
        if not isinstance(item, dict):
            raise ValueError(f"{label}[{idx}] must be an object.")
        cid = item.get("id")
        if not isinstance(cid, str) or not cid.strip():
            raise ValueError(f"{label}[{idx}] missing valid 'id'.")
        if cid in indexed:
            raise ValueError(f"Duplicate prediction id {cid} in {label}")
        indexed[cid] = item

    pred_ids = set(indexed.keys())
    missing = sorted(dataset_ids - pred_ids)
    extra = sorted(pred_ids - dataset_ids)
    if missing or extra:
        raise ValueError(f"{label} prediction ID set mismatch: missing={missing}, extra={extra}")
    return indexed


def validate_baseline_or_legacy_pred(
    pred: dict[str, Any], case: dict[str, Any], is_v3: bool, is_baseline: bool
) -> tuple[str | None, float | None, list[str] | None, list[str]]:
    """Validate legacy 1.x skill or raw baseline predictions."""
    cid = case["id"]
    violations: list[str] = []
    verdict = pred.get("verdict")
    score = pred.get("score")

    if case["case_type"] == "degradation":
        status = pred.get("assessment_status")
        if status is not None and status not in VALID_ASSESSMENT_STATUSES:
            raise ValueError(f"{cid}: invalid assessment_status={status!r}")
        if verdict is not None and verdict not in VALID_VERDICTS:
            raise ValueError(f"{cid}: invalid verdict={verdict!r}")
        if score is not None and (not is_finite_number(score) or score < 0 or score > 100):
            raise ValueError(f"{cid}: invalid score={score!r}")
        return verdict, score, None, violations

    if verdict not in VALID_VERDICTS:
        raise ValueError(f"{cid}: invalid verdict={verdict!r}")
    if not is_finite_number(score) or score < 0 or score > 100:
        raise ValueError(f"{cid}: score must be finite number in 0..100, got {score!r}")

    if is_baseline and "triggered_redlines" not in pred:
        return verdict, float(score), None, violations

    tr = pred.get("triggered_redlines")
    if tr is None and is_baseline:
        return verdict, float(score), None, violations
    if not isinstance(tr, list):
        raise ValueError(f"{cid}: triggered_redlines must be a list")
    if len(set(tr)) != len(tr):
        raise ValueError(f"{cid}: duplicate redlines in triggered_redlines={tr}")

    allowed_rl = BRANCH_REDLINES[case["gender"]] if is_v3 else LEGACY_REDLINES
    for code in tr:
        if not isinstance(code, str) or code not in allowed_rl:
            raise ValueError(f"{cid}: invalid/cross-branch redline {code!r} for gender={case['gender']}")

    # Legacy consistency rules
    if tr and verdict == "pass":
        violations.append(f"{cid}: pass despite triggered_redlines={tr}")
    if len(tr) == 1 and score > 70:
        violations.append(f"{cid}: single redline {tr} but score={score} > 70")
    if len(tr) >= 2 and score > 62:
        violations.append(f"{cid}: >=2 redlines {tr} but score={score} > 62")
    if not tr and verdict == "pass" and score < 80:
        violations.append(f"{cid}: pass with score={score} < 80")
    if not tr and verdict == "fail" and score >= 80:
        violations.append(f"{cid}: fail with 0 redlines and score={score} >= 80")

    return verdict, float(score), tr, violations


def evaluate_branch(
    cases: list[dict[str, Any]],
    preds: dict[str, dict[str, Any]],
    is_v3: bool,
    is_baseline: bool,
    branch_name: str,
) -> dict[str, Any]:
    evaluable_cases = [c for c in cases if c["case_type"] == "evaluable"]
    degradation_cases = [c for c in cases if c["case_type"] == "degradation"]

    total_eval = len(evaluable_cases)
    correct = 0
    exp_pass = 0
    exp_fail = 0
    ugly_pass_through = 0
    good_false_reject = 0
    good_scores: list[float] = []
    ugly_scores: list[float] = []

    # Redline metrics
    has_redline_output = False
    fail_with_exp_rl = 0
    primary_hit_cases = 0
    legacy_any_hit_cases = 0
    tp_codes = 0
    pred_codes_total = 0
    exp_codes_total = 0
    good_false_redline_cases = 0

    # Hat/accessory subset
    hat_good_total = 0
    hat_good_false_reject = 0

    # Violations
    cross_gender_code_violations = 0
    root_cap_violations = 0
    math_and_status_violations = 0
    coverage_violations = 0
    degradation_mismatch_count = 0
    violation_details: list[str] = []

    by_body: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})
    by_scene: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})

    for c in cases:
        cid = c["id"]
        pred = preds[cid]

        if is_v3 and not is_baseline:
            # Strict V3 Skill record validation & full recomputation
            p_branch = pred.get("branch")
            if p_branch != c["gender"]:
                cross_gender_code_violations += 1
                violation_details.append(
                    f"{cid}: prediction.branch={p_branch!r} != dataset.gender={c['gender']!r}"
                )
                continue

            recomp, errs = compute_v3_audit(pred)
            if errs or recomp is None:
                if recomp and recomp.get("cross_gender_violations", 0) > 0:
                    cross_gender_code_violations += recomp["cross_gender_violations"]
                math_and_status_violations += len(errs)
                for e in errs:
                    violation_details.append(f"{cid}: {e}")
                continue

            # Verify required submitted fields match recomputed truth
            sub_status = pred.get("assessment_status")
            sub_score = pred.get("score")
            sub_verdict = pred.get("verdict")
            if sub_status != recomp["assessment_status"]:
                math_and_status_violations += 1
                violation_details.append(
                    f"{cid}: assessment_status={sub_status!r} != recomputed {recomp['assessment_status']!r}"
                )
            if sub_score != recomp["final_score"]:
                if recomp["applied_cap"] is not None and sub_score is not None and is_strict_int(sub_score) and sub_score > recomp["applied_cap"]:
                    root_cap_violations += 1
                math_and_status_violations += 1
                violation_details.append(
                    f"{cid}: score={sub_score!r} != recomputed final_score={recomp['final_score']!r}"
                )
            if sub_verdict != recomp["verdict"]:
                math_and_status_violations += 1
                violation_details.append(
                    f"{cid}: verdict={sub_verdict!r} != recomputed {recomp['verdict']!r}"
                )

            # Optional echoed derived fields MUST match if provided
            for opt_key in ("rescaled_score", "applied_cap", "card_color", "triggered_redlines"):
                if opt_key in pred:
                    sub_val = pred[opt_key]
                    exp_val = recomp[opt_key]
                    if opt_key == "triggered_redlines" and isinstance(sub_val, list):
                        if sorted(set(sub_val)) != exp_val or len(sub_val) != len(set(sub_val)):
                            math_and_status_violations += 1
                            violation_details.append(f"{cid}: echoed triggered_redlines={sub_val} != {exp_val}")
                    elif sub_val != exp_val:
                        math_and_status_violations += 1
                        violation_details.append(f"{cid}: echoed {opt_key}={sub_val!r} != {exp_val!r}")

            if c["case_type"] == "degradation":
                if recomp["assessment_status"] != c["expected_assessment_status"]:
                    degradation_mismatch_count += 1
                    violation_details.append(
                        f"{cid}: degradation status={recomp['assessment_status']!r} != expected {c['expected_assessment_status']!r}"
                    )
                continue

            # Evaluable case: refusing to produce final assessment is a coverage violation!
            if recomp["assessment_status"] != "final":
                coverage_violations += 1
                violation_details.append(
                    f"{cid}: evaluable case refused/degraded to {recomp['assessment_status']!r}"
                )
                continue

            has_redline_output = True
            p_verdict = recomp["verdict"]
            p_score = float(recomp["final_score"])
            p_codes = set(recomp["triggered_redlines"])
        else:
            # Legacy 1.x or raw baseline
            p_verdict, p_score, tr_list, leg_vios = validate_baseline_or_legacy_pred(pred, c, is_v3, is_baseline)
            if leg_vios:
                math_and_status_violations += len(leg_vios)
                violation_details.extend(leg_vios)
            if c["case_type"] == "degradation":
                if pred.get("assessment_status") != c["expected_assessment_status"]:
                    degradation_mismatch_count += 1
                continue
            if tr_list is not None:
                has_redline_output = True
                p_codes = set(tr_list)
            else:
                p_codes = None

        # Evaluable binary & redline accounting
        ev = c["expected_verdict"]
        bt = c["body_type"]
        sc = c["scene"]
        by_body[bt]["total"] += 1
        by_scene[sc]["total"] += 1

        is_ok = p_verdict == ev
        if is_ok:
            correct += 1
            by_body[bt]["correct"] += 1
            by_scene[sc]["correct"] += 1

        if ev == "pass":
            exp_pass += 1
            if p_score is not None:
                good_scores.append(p_score)
            if p_verdict == "fail":
                good_false_reject += 1
            if c.get("is_hat_accessory_case"):
                hat_good_total += 1
                if p_verdict == "fail":
                    hat_good_false_reject += 1
            if p_codes is not None and len(p_codes) > 0:
                good_false_redline_cases += 1
        else:
            exp_fail += 1
            if p_score is not None:
                ugly_scores.append(p_score)
            if p_verdict == "pass":
                ugly_pass_through += 1

        if p_codes is not None:
            exp_set = set(c["expected_redlines"])
            pred_codes_total += len(p_codes)
            exp_codes_total += len(exp_set)
            tp_codes += len(p_codes & exp_set)
            if ev == "fail" and exp_set:
                fail_with_exp_rl += 1
                if exp_set.issubset(p_codes):
                    primary_hit_cases += 1
                if p_codes & exp_set:
                    legacy_any_hit_cases += 1

    avg_good = round(sum(good_scores) / len(good_scores), 1) if good_scores else None
    avg_ugly = round(sum(ugly_scores) / len(ugly_scores), 1) if ugly_scores else None
    gap = round(avg_good - avg_ugly, 1) if (avg_good is not None and avg_ugly is not None) else None

    total_violations = (
        cross_gender_code_violations
        + root_cap_violations
        + math_and_status_violations
        + coverage_violations
        + degradation_mismatch_count
    )

    return {
        "branch": branch_name,
        "total_evaluable": total_eval,
        "total_degradation": len(degradation_cases),
        "expected_pass": exp_pass,
        "expected_fail": exp_fail,
        "accuracy_pct": pct(correct, total_eval),
        "ugly_pass_through_pct": pct(ugly_pass_through, exp_fail),
        "good_false_reject_pct": pct(good_false_reject, exp_pass),
        "primary_redline_hit_pct": pct(primary_hit_cases, fail_with_exp_rl) if has_redline_output else None,
        "legacy_any_hit_pct": pct(legacy_any_hit_cases, fail_with_exp_rl) if has_redline_output else None,
        "redline_precision_pct": pct(tp_codes, pred_codes_total) if has_redline_output else None,
        "redline_recall_pct": pct(tp_codes, exp_codes_total) if has_redline_output else None,
        "good_false_redline_pct": pct(good_false_redline_cases, exp_pass) if has_redline_output else None,
        "hat_accessory_false_reject_pct": pct(hat_good_false_reject, hat_good_total),
        "avg_score_on_good": avg_good,
        "avg_score_on_ugly": avg_ugly,
        "score_gap": gap,
        "cross_gender_code_violations": cross_gender_code_violations,
        "root_cap_violations": root_cap_violations,
        "math_and_status_violations": math_and_status_violations,
        "coverage_violations": coverage_violations,
        "degradation_mismatch_count": degradation_mismatch_count,
        "total_violations": total_violations,
        "violation_details": violation_details,
        "by_body_type": {k: {"accuracy_pct": pct(v["correct"], v["total"]), **v} for k, v in sorted(by_body.items())},
        "by_scene": {k: {"accuracy_pct": pct(v["correct"], v["total"]), **v} for k, v in sorted(by_scene.items())},
    }


def check_strict_gate(res: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if res["expected_pass"] <= 0 or res["expected_fail"] <= 0:
        reasons.append(f"[{res['branch']}] missing positive or negative evaluable cases")
    if res["ugly_pass_through_pct"] is None or res["ugly_pass_through_pct"] > 10.0:
        reasons.append(f"[{res['branch']}] ugly_pass_through_pct={res['ugly_pass_through_pct']} > 10.0%")
    if res["good_false_reject_pct"] is None or res["good_false_reject_pct"] > 15.0:
        reasons.append(f"[{res['branch']}] good_false_reject_pct={res['good_false_reject_pct']} > 15.0%")
    if res["primary_redline_hit_pct"] is None or res["primary_redline_hit_pct"] < 75.0:
        reasons.append(f"[{res['branch']}] primary_redline_hit_pct={res['primary_redline_hit_pct']} < 75.0%")
    if res["total_violations"] > 0:
        reasons.append(f"[{res['branch']}] total_violations={res['total_violations']} != 0")
    return len(reasons) == 0, reasons


def render_markdown(
    version: str,
    branch_results: dict[str, dict[str, Any]],
    base_results: dict[str, dict[str, Any]] | None,
    use_emoji: bool = True,
) -> str:
    ok_mark = "✅" if use_emoji else "[PASS]"
    no_mark = "❌" if use_emoji else "[FAIL]"
    lines: list[str] = [
        f"# 亚洲穿搭审美安检门评测统计报告（数据版本：`{version}`）",
        "",
    ]

    for bname, sres in branch_results.items():
        bres = base_results.get(bname) if base_results else None
        gate_ok, gate_reasons = check_strict_gate(sres)
        lines.append(f"## 分支：`{bname}`（正式可评 `{sres['total_evaluable']}`：正 `{sres['expected_pass']}` / 反 `{sres['expected_fail']}`｜降级样例 `{sres['total_degradation']}`）")
        lines.append("")

        syc_ok = ok_mark if (sres["ugly_pass_through_pct"] is not None and sres["ugly_pass_through_pct"] <= 10.0) else no_mark
        rej_ok = ok_mark if (sres["good_false_reject_pct"] is not None and sres["good_false_reject_pct"] <= 15.0) else no_mark
        hit_ok = ok_mark if (sres["primary_redline_hit_pct"] is not None and sres["primary_redline_hit_pct"] >= 75.0) else no_mark
        vio_ok = ok_mark if sres["total_violations"] == 0 else no_mark

        if bres:
            lines.append("| 指标 | 原版裸 AI | 加载本 Skill | 验收硬线 | 状态 |")
            lines.append("| --- | --- | --- | --- | --- |")
            lines.append(f"| 二分类准确率 | {fmt_pct(bres['accuracy_pct'])} | **{fmt_pct(sres['accuracy_pct'])}** | 隐含 >= 90.0% | - |")
            lines.append(f"| 彩虹屁误放行率（丑判好） | {fmt_pct(bres['ugly_pass_through_pct'])} | **{fmt_pct(sres['ugly_pass_through_pct'])}** | <= 10.0% | {syc_ok} |")
            lines.append(f"| 好穿搭误杀率（好判丑） | {fmt_pct(bres['good_false_reject_pct'])} | **{fmt_pct(sres['good_false_reject_pct'])}** | <= 15.0% | {rej_ok} |")
            lines.append(f"| 核心主红线命中率 | {fmt_pct(bres['primary_redline_hit_pct'])} | **{fmt_pct(sres['primary_redline_hit_pct'])}** | >= 75.0% | {hit_ok} |")
            lines.append(f"| 红线精确率 / 召回率（报告） | {fmt_pct(bres['redline_precision_pct'])} / {fmt_pct(bres['redline_recall_pct'])} | **{fmt_pct(sres['redline_precision_pct'])} / {fmt_pct(sres['redline_recall_pct'])}** | 报告指标 | - |")
            lines.append(f"| 好穿搭红线误触率（报告） | {fmt_pct(bres['good_false_redline_pct'])} | **{fmt_pct(sres['good_false_redline_pct'])}** | 报告指标 | - |")
            lines.append(f"| 帽饰专项误杀率（报告） | {fmt_pct(bres['hat_accessory_false_reject_pct'])} | **{fmt_pct(sres['hat_accessory_false_reject_pct'])}** | 报告指标 | - |")
            lines.append(f"| 规则与状态违例总数 | {bres['total_violations']} | **{sres['total_violations']}** | 必须 = 0 | {vio_ok} |")
        else:
            lines.append("| 指标 | 加载本 Skill | 验收硬线 | 状态 |")
            lines.append("| --- | --- | --- | --- |")
            lines.append(f"| 二分类准确率 | **{fmt_pct(sres['accuracy_pct'])}** | 隐含 >= 90.0% | - |")
            lines.append(f"| 彩虹屁误放行率（丑判好） | **{fmt_pct(sres['ugly_pass_through_pct'])}** | <= 10.0% | {syc_ok} |")
            lines.append(f"| 好穿搭误杀率（好判丑） | **{fmt_pct(sres['good_false_reject_pct'])}** | <= 15.0% | {rej_ok} |")
            lines.append(f"| 核心主红线命中率 | **{fmt_pct(sres['primary_redline_hit_pct'])}** | >= 75.0% | {hit_ok} |")
            lines.append(f"| 红线精确率 / 召回率（报告） | **{fmt_pct(sres['redline_precision_pct'])} / {fmt_pct(sres['redline_recall_pct'])}** | 报告指标 | - |")
            lines.append(f"| 好穿搭红线误触率（报告） | **{fmt_pct(sres['good_false_redline_pct'])}** | 报告指标 | - |")
            lines.append(f"| 帽饰专项误杀率（报告） | **{fmt_pct(sres['hat_accessory_false_reject_pct'])}** | 报告指标 | - |")
            lines.append(f"| 规则与状态违例总数 | **{sres['total_violations']}** | 必须 = 0 | {vio_ok} |")

        lines.append("")
        lines.append(f"- 严格门禁判定：`{'PASS' if gate_ok else 'FAIL'}`" + ("" if gate_ok else f"（{'; '.join(gate_reasons)}）"))
        if sres["violation_details"]:
            lines.append("- 违例明细：")
            for vd in sres["violation_details"]:
                lines.append(f"  - {vd}")
        lines.append("")

    return "\n".join(lines)


def scan_text_bytes(rel: str, raw_bytes: bytes) -> list[str]:
    issues: list[str] = []
    try:
        text = raw_bytes.decode("utf-8-sig")
    except Exception as exc:
        issues.append(f"BLOCKER: Failed to decode UTF-8 publishable file {rel}: {exc}")
        return issues

    if BASE64_IMG_RE.search(text):
        issues.append(f"BLOCKER: Embedded base64 image found in {rel}")
    if HOST_ABS_PATH_RE.search(text):
        issues.append(f"BLOCKER: Host absolute path leak detected in {rel}")
    return issues


def check_release_hygiene(root: Path) -> int:
    """Audit publishable worktree files while allowing local gitignored private profiles/logs."""
    root = root.resolve()
    if not (root / "SKILL.md").exists():
        print(f"[HYGIENE FAILED] {root} does not look like a Skill root (SKILL.md missing).")
        return 1

    issues: list[str] = []
    local_notes: list[str] = []
    allow_set = set(RELEASE_ALLOWLIST)
    present_publishable: set[str] = set()

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel.startswith(".git/"):
            continue
        if "__pycache__/" in rel or path.suffix.lower() in {".pyc", ".pyo"}:
            local_notes.append(f"Python cache artifact (excluded from allowlist ZIP): {rel}")
            continue
        in_local_only = any(rel.startswith(prefix + "/") for prefix in LOCAL_ONLY_DIRS)
        if in_local_only and path.name != ".gitkeep":
            local_notes.append(f"Local-only private/eval file (kept in worktree, excluded from ZIP): {rel}")
            continue

        present_publishable.add(rel)
        if path.suffix.lower() in DISALLOWED_PUBLISH_EXTS:
            issues.append(f"BLOCKER: Disallowed media/document file in publishable path: {rel}")
            continue
        if path.name == ".gitkeep" and path.stat().st_size != 0:
            issues.append(f"BLOCKER: .gitkeep must be empty: {rel}")
            continue
        if rel not in allow_set:
            issues.append(f"BLOCKER: Unexpected file outside RELEASE_ALLOWLIST: {rel}")
            continue
        if path.suffix.lower() in TEXT_SCAN_EXTS:
            try:
                raw_bytes = path.read_bytes()
            except Exception as exc:
                issues.append(f"BLOCKER: Could not read {rel}: {exc}")
                continue
            issues.extend(scan_text_bytes(rel, raw_bytes))

    missing_required = sorted(allow_set - present_publishable)
    for m in missing_required:
        issues.append(f"BLOCKER: Missing required release file: {m}")

    gitignore = root / ".gitignore"
    if not gitignore.exists():
        issues.append("BLOCKER: .gitignore missing.")
    else:
        active_rules = {
            line.strip()
            for line in gitignore.read_text(encoding="utf-8-sig").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        for prefix in LOCAL_ONLY_DIRS:
            if f"{prefix}/*" not in active_rules:
                issues.append(f"BLOCKER: .gitignore missing active rule '{prefix}/*'")

    if issues:
        print("[HYGIENE FAILED]")
        for item in issues:
            print(" -", item)
        return 1

    print(f"[HYGIENE PASSED] Worktree publish candidates verified ({len(allow_set)} allowlisted files, 0 privacy/media leaks).")
    if local_notes:
        print("[NOTE] Local-only files kept in worktree (excluded by allowlist packager):")
        for note in local_notes:
            print(" -", note)
    return 0


def check_release_zip(zip_path: Path) -> int:
    """Strictly verify final release ZIP against exact RELEASE_ALLOWLIST equality + content scan."""
    zip_path = zip_path.resolve()
    if not zip_path.exists():
        print(f"[ZIP AUDIT FAILED] File not found: {zip_path}")
        return 1

    issues: list[str] = []
    seen_raw_names: set[str] = set()
    rel_entries: set[str] = set()
    allow_set = set(RELEASE_ALLOWLIST)

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            infos = zf.infolist()
            if not infos:
                issues.append("BLOCKER: ZIP archive is empty.")
            for info in infos:
                name = info.filename
                if name in seen_raw_names:
                    issues.append(f"BLOCKER: Duplicate ZIP entry: {name}")
                seen_raw_names.add(name)

                if name.endswith("/"):
                    continue
                if "\\" in name or name.startswith("/") or ".." in Path(name).parts:
                    issues.append(f"BLOCKER: Unsafe path traversal or backslash in ZIP entry: {name}")
                    continue
                # Reject Unix symlinks (0o120000 in external_attr >> 16)
                unix_mode = info.external_attr >> 16
                if (unix_mode & 0o170000) == 0o120000:
                    issues.append(f"BLOCKER: Symlink entry disallowed in ZIP: {name}")
                    continue

                if name.startswith("fashion-aesthetic-judge/"):
                    rel = name[len("fashion-aesthetic-judge/"):]
                else:
                    rel = name

                if rel in rel_entries:
                    issues.append(f"BLOCKER: Normalized duplicate entry: {rel}")
                    continue
                rel_entries.add(rel)

                suffix = Path(rel).suffix.lower()
                if suffix in DISALLOWED_PUBLISH_EXTS:
                    issues.append(f"BLOCKER: Disallowed media file inside ZIP: {rel}")
                    continue
                if Path(rel).name == ".gitkeep" and info.file_size != 0:
                    issues.append(f"BLOCKER: Non-empty .gitkeep inside ZIP: {rel}")
                    continue

                if suffix in TEXT_SCAN_EXTS:
                    try:
                        data = zf.read(info)
                    except Exception as exc:
                        issues.append(f"BLOCKER: Unreadable ZIP entry {rel}: {exc}")
                        continue
                    issues.extend(scan_text_bytes(f"ZIP:{rel}", data))
    except Exception as exc:
        print(f"[ZIP AUDIT FAILED] Cannot open ZIP {zip_path}: {exc}")
        return 1

    extra = sorted(rel_entries - allow_set)
    missing = sorted(allow_set - rel_entries)
    for e in extra:
        issues.append(f"BLOCKER: Unexpected/private file inside ZIP (outside allowlist): {e}")
    for m in missing:
        issues.append(f"BLOCKER: Missing required file in ZIP: {m}")

    if issues:
        print(f"[ZIP AUDIT FAILED] {zip_path}")
        for item in issues:
            print(" -", item)
        return 1

    print(f"[ZIP AUDIT PASSED] {zip_path.name} matches exact {len(allow_set)}-file release allowlist with 0 leaks.")
    return 0


def main() -> int:
    utf8_ok = configure_stdout_utf8()

    parser = argparse.ArgumentParser(description="Fashion Aesthetic Judge V3.2 evaluator and release auditor.")
    parser.add_argument("--dataset", type=Path, help="Path to ground-truth dataset JSON")
    parser.add_argument("--baseline", type=Path, help="Optional path to raw AI baseline predictions JSON")
    parser.add_argument("--skill", type=Path, help="Path to skill predictions JSON")
    parser.add_argument("--out-md", type=Path, help="Optional Markdown report output path")
    parser.add_argument("--out-json", type=Path, help="Optional JSON summary output path")
    parser.add_argument("--strict-gate", action="store_true", help="Exit non-zero if any branch fails strict acceptance gates")
    parser.add_argument("--require-both-branches", action="store_true", help="With --strict-gate, require both women and men branches present")
    parser.add_argument("--check-hygiene", type=Path, help="Check Skill worktree publish candidates for leaks/drift")
    parser.add_argument("--check-zip", type=Path, help="Audit final release ZIP against exact allowlist and content scan")
    args = parser.parse_args()

    ran_audit = False
    audit_rc = 0
    if args.check_hygiene is not None:
        ran_audit = True
        if check_release_hygiene(args.check_hygiene) != 0:
            audit_rc = 1
    if args.check_zip is not None:
        ran_audit = True
        if check_release_zip(args.check_zip) != 0:
            audit_rc = 1

    if ran_audit and not args.dataset and not args.skill:
        return audit_rc

    if not args.dataset or not args.skill:
        parser.error("Provide --dataset and --skill (or --check-hygiene / --check-zip).")

    version, is_v3, cases = validate_dataset(load_json(args.dataset))
    dataset_ids = {c["id"] for c in cases}
    skill_preds = load_predictions(args.skill, dataset_ids, "skill")
    base_preds = load_predictions(args.baseline, dataset_ids, "baseline") if args.baseline else None

    branches_present = sorted({c["gender"] for c in cases})
    branch_results: dict[str, dict[str, Any]] = {}
    base_results: dict[str, dict[str, Any]] | None = {} if base_preds else None

    for b in branches_present:
        bcases = [c for c in cases if c["gender"] == b]
        branch_results[b] = evaluate_branch(bcases, skill_preds, is_v3, is_baseline=False, branch_name=b)
        if base_preds is not None and base_results is not None:
            base_results[b] = evaluate_branch(bcases, base_preds, is_v3, is_baseline=True, branch_name=b)

    if len(branches_present) > 1:
        branch_results["overall"] = evaluate_branch(cases, skill_preds, is_v3, is_baseline=False, branch_name="overall")
        if base_preds is not None and base_results is not None:
            base_results["overall"] = evaluate_branch(cases, base_preds, is_v3, is_baseline=True, branch_name="overall")

    md_console = render_markdown(version, branch_results, base_results, use_emoji=utf8_ok)
    print(md_console)

    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(render_markdown(version, branch_results, base_results, use_emoji=True), encoding="utf-8")
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(
            json.dumps({"version": version, "skill": branch_results, "baseline": base_results}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    final_rc = audit_rc
    if args.strict_gate:
        if args.require_both_branches and set(branches_present) != {"women", "men"}:
            print(f"[STRICT GATE FAILED] Missing required branch: present={branches_present}")
            final_rc = 1
        for b in branches_present:
            ok, reasons = check_strict_gate(branch_results[b])
            if not ok:
                print(f"[STRICT GATE FAILED] {'; '.join(reasons)}")
                final_rc = 1

    return final_rc


if __name__ == "__main__":
    sys.exit(main())
