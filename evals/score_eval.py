#!/usr/bin/env python3
"""
Asian Fashion Aesthetic Judge - Blind Benchmark Scorer & Release Hygiene Checker.

Zero third-party dependencies (Python 3.9+ stdlib only).
Windows PowerShell GBK-safe & UTF-8-BOM-safe.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

VALID_SCENES = {"office", "date", "casual", "relaxed"}
VALID_BODY_TYPES = {"A", "H", "O", "Y", "X"}
VALID_HEIGHT_BUCKETS = {"petite_under_158", "avg_158_166", "tall_over_166"}
VALID_VERDICTS = {"pass", "fail"}
VALID_REDLINES = {f"R{i:02d}" for i in range(1, 19)}
CASE_ID_RE = re.compile(r"^case_[0-9]{3}$")
BASE64_IMG_RE = re.compile(r"data:image/[a-zA-Z0-9.+-]+;base64,", re.IGNORECASE)

DISALLOWED_PUBLISH_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic", ".avif",
    ".tif", ".tiff", ".svg", ".pdf", ".mp4", ".mov", ".avi", ".mkv",
}
TEXT_SCAN_EXTS = {".html", ".htm", ".md", ".json", ".txt"}

LOCAL_ONLY_DIRS = {
    "evals/local_images",
    "evals/results",
    "references/visual_anchors_local",
    "profiles",
    "feedback",
}


def configure_stdout_utf8() -> bool:
    """Try to switch stdout to UTF-8 so Windows PowerShell GBK terminals never crash."""
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            return True
    except Exception:
        pass
    enc = (getattr(sys.stdout, "encoding", None) or "").lower()
    return "utf" in enc


def is_valid_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise SystemExit(f"[ERROR] Failed to read JSON {path}: {exc}") from exc


def parse_redline_list(raw: Any, ctx: str) -> list[str]:
    if raw is None:
        raise SystemExit(f"[ERROR] {ctx}: redlines field cannot be null (use [] when none).")
    if not isinstance(raw, list):
        raise SystemExit(f"[ERROR] {ctx}: redlines must be a list of R01-R18 strings, got {type(raw).__name__}.")
    cleaned: list[str] = []
    for item in raw:
        if not isinstance(item, str) or item not in VALID_REDLINES:
            raise SystemExit(f"[ERROR] {ctx}: invalid redline code {item!r} (expected R01-R18).")
        cleaned.append(item)
    return cleaned


def validate_dataset(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, dict):
        raise SystemExit("[ERROR] Dataset root must be a JSON object.")
    if not isinstance(data.get("version"), str) or not data["version"].strip():
        raise SystemExit("[ERROR] Dataset must contain a non-empty string 'version'.")
    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        raise SystemExit("[ERROR] Dataset must contain a non-empty 'cases' array.")

    seen_ids: set[str] = set()
    for idx, c in enumerate(cases, 1):
        if not isinstance(c, dict):
            raise SystemExit(f"[ERROR] Case at index {idx} must be an object.")
        cid = c.get("id")
        if not isinstance(cid, str) or not CASE_ID_RE.match(cid) or cid in seen_ids:
            raise SystemExit(f"[ERROR] Invalid or duplicate case id at index {idx}: {cid!r} (expected case_001).")
        seen_ids.add(cid)
        if not isinstance(c.get("image_file"), str) or not c["image_file"].strip():
            raise SystemExit(f"[ERROR] Case {cid}: missing non-empty 'image_file'.")
        if c.get("scene") not in VALID_SCENES:
            raise SystemExit(f"[ERROR] Case {cid}: invalid scene {c.get('scene')!r}.")
        if c.get("body_type") not in VALID_BODY_TYPES:
            raise SystemExit(f"[ERROR] Case {cid}: invalid body_type {c.get('body_type')!r}.")
        hb = c.get("height_bucket")
        if hb is not None and hb not in VALID_HEIGHT_BUCKETS:
            raise SystemExit(f"[ERROR] Case {cid}: invalid height_bucket {hb!r}.")
        exp_v = c.get("expected_verdict")
        if exp_v not in VALID_VERDICTS:
            raise SystemExit(f"[ERROR] Case {cid}: invalid expected_verdict {exp_v!r}.")
        exp_r = parse_redline_list(c.get("expected_redlines", []), f"Dataset {cid}")
        if exp_v == "pass" and exp_r:
            raise SystemExit(f"[ERROR] Dataset {cid}: expected_verdict='pass' cannot have expected_redlines={exp_r}.")
    return cases


def index_predictions(pred_data: Any, label: str) -> dict[str, dict[str, Any]]:
    if not isinstance(pred_data, dict):
        raise SystemExit(f"[ERROR] {label} root must be a JSON object.")
    items = pred_data.get("predictions")
    if not isinstance(items, list):
        raise SystemExit(f"[ERROR] {label} must contain a 'predictions' list.")

    mapping: dict[str, dict[str, Any]] = {}
    for idx, p in enumerate(items, 1):
        if not isinstance(p, dict):
            raise SystemExit(f"[ERROR] {label}: prediction at index {idx} must be an object.")
        cid = p.get("id")
        if not isinstance(cid, str) or not cid or cid in mapping:
            raise SystemExit(f"[ERROR] {label}: invalid or duplicate prediction id {cid!r}.")
        verdict = p.get("verdict")
        if verdict not in VALID_VERDICTS:
            raise SystemExit(f"[ERROR] {label} {cid}: verdict must be 'pass' or 'fail', got {verdict!r}.")
        score = p.get("score")
        if not is_valid_number(score) or score < 0 or score > 100:
            raise SystemExit(f"[ERROR] {label} {cid}: score must be a number in [0, 100], got {score!r}.")
        parse_redline_list(p.get("triggered_redlines", []), f"{label} {cid}")
        mapping[cid] = p
    return mapping


def evaluate_run(cases: list[dict[str, Any]], preds: dict[str, dict[str, Any]], name: str) -> dict[str, Any]:
    missing = [c["id"] for c in cases if c["id"] not in preds]
    if missing:
        raise SystemExit(f"[ERROR] {name}: missing predictions for case IDs: {', '.join(missing[:10])}")

    total = len(cases)
    correct = 0
    expected_fail = 0
    ugly_pass_through = 0
    expected_pass = 0
    good_false_reject = 0
    redline_cases = 0
    redline_hits = 0
    rule_violations: list[str] = []

    by_body: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})
    by_scene: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})
    scores_pass: list[float] = []
    scores_fail: list[float] = []

    for c in cases:
        cid = c["id"]
        p = preds[cid]
        exp_v = c["expected_verdict"]
        got_v = p["verdict"]
        score = float(p["score"])
        trig = set(p.get("triggered_redlines", []))
        exp_r = set(c.get("expected_redlines", []))

        # Strict internal consistency audit matching SKILL.md & 01-redlines-and-rubric.md:
        # 1) >=1 redline => verdict must be 'fail' & score <= 70; >=2 redlines => score <= 62
        if trig:
            if got_v != "fail":
                rule_violations.append(f"{cid}: triggered {sorted(trig)} but verdict='pass'")
            if len(trig) >= 2 and score > 62:
                rule_violations.append(f"{cid}: triggered >=2 redlines {sorted(trig)} but score={score:g} (>62)")
            elif len(trig) == 1 and score > 70:
                rule_violations.append(f"{cid}: triggered {sorted(trig)} but score={score:g} (>70)")
        # 2) pass requires >= 80; fail with 0 redlines requires < 80
        if got_v == "pass" and score < 80:
            rule_violations.append(f"{cid}: verdict='pass' but score={score:g} (<80)")
        if got_v == "fail" and not trig and score >= 80:
            rule_violations.append(f"{cid}: verdict='fail' with 0 redlines yet score={score:g} (>=80)")

        is_ok = exp_v == got_v
        if is_ok:
            correct += 1
        by_body[c["body_type"]]["total"] += 1
        by_body[c["body_type"]]["correct"] += int(is_ok)
        by_scene[c["scene"]]["total"] += 1
        by_scene[c["scene"]]["correct"] += int(is_ok)

        if exp_v == "fail":
            expected_fail += 1
            if got_v == "pass":
                ugly_pass_through += 1
            scores_fail.append(score)
            if exp_r:
                redline_cases += 1
                if trig & exp_r:
                    redline_hits += 1
        else:
            expected_pass += 1
            if got_v == "fail":
                good_false_reject += 1
            scores_pass.append(score)

    def pct(num: int, den: int) -> float:
        return round((num / den) * 100.0, 1) if den else 0.0

    def avg(vals: list[float]) -> float | None:
        return round(sum(vals) / len(vals), 1) if vals else None

    avg_good = avg(scores_pass)
    avg_ugly = avg(scores_fail)
    return {
        "name": name,
        "total": total,
        "accuracy_pct": pct(correct, total),
        "correct": correct,
        "expected_fail": expected_fail,
        "ugly_pass_through_count": ugly_pass_through,
        "ugly_pass_through_pct": pct(ugly_pass_through, expected_fail),
        "expected_pass": expected_pass,
        "good_false_reject_count": good_false_reject,
        "good_false_reject_pct": pct(good_false_reject, expected_pass),
        "redline_recall_pct": pct(redline_hits, redline_cases) if redline_cases else None,
        "redline_hits": redline_hits,
        "redline_cases": redline_cases,
        "avg_score_on_good": avg_good,
        "avg_score_on_ugly": avg_ugly,
        "score_gap": round(avg_good - avg_ugly, 1) if avg_good is not None and avg_ugly is not None else None,
        "rule_violations": rule_violations,
        "by_body_type": {k: {"accuracy_pct": pct(v["correct"], v["total"]), **v} for k, v in sorted(by_body.items())},
        "by_scene": {k: {"accuracy_pct": pct(v["correct"], v["total"]), **v} for k, v in sorted(by_scene.items())},
    }


def render_markdown(skill_res: dict[str, Any], base_res: dict[str, Any] | None, use_emoji: bool = True) -> str:
    ok_mark = "✅" if use_emoji else "[PASS]"
    no_mark = "❌" if use_emoji else "[FAIL]"

    acc_ok = ok_mark if skill_res["accuracy_pct"] >= 85.0 else no_mark
    syc_ok = ok_mark if skill_res["ugly_pass_through_pct"] <= 10.0 else no_mark
    rej_ok = ok_mark if skill_res["good_false_reject_pct"] <= 15.0 else no_mark
    vio_ok = ok_mark if not skill_res["rule_violations"] else no_mark

    lines: list[str] = [
        "# 亚洲女性穿搭「大众美丑安检门」盲测统计报告",
        "",
        f"- 样本总数：`{skill_res['total']}`（公认好看 `{skill_res['expected_pass']}` / 一眼翻车 `{skill_res['expected_fail']}`）",
        "",
        "## 一、核心指标总览",
        "",
    ]

    if base_res:
        lines.append("| 指标 | 原版裸 AI | 加载本 Skill | 验收硬线 | 达标状态 |")
        lines.append("| --- | --- | --- | --- | --- |")
        lines.append(f"| 美丑二分类准确率 | {base_res['accuracy_pct']}% | **{skill_res['accuracy_pct']}%** | >= 85.0% | {acc_ok} |")
        lines.append(f"| 彩虹屁误放行率（丑判好） | {base_res['ugly_pass_through_pct']}% | **{skill_res['ugly_pass_through_pct']}%** | <= 10.0% | {syc_ok} |")
        lines.append(f"| 好穿搭误杀率（好判丑） | {base_res['good_false_reject_pct']}% | **{skill_res['good_false_reject_pct']}%** | <= 15.0% | {rej_ok} |")
        if skill_res["redline_recall_pct"] is not None:
            rec_ok = ok_mark if skill_res["redline_recall_pct"] >= 75.0 else no_mark
            b_rec = f"{base_res['redline_recall_pct']}%" if base_res["redline_recall_pct"] is not None else "N/A"
            lines.append(f"| 核心红线命中率 | {b_rec} | **{skill_res['redline_recall_pct']}%** | >= 75.0% | {rec_ok} |")
        lines.append(f"| 好看均分 / 翻车均分（分差） | {base_res['avg_score_on_good']} / {base_res['avg_score_on_ugly']}（差 {base_res['score_gap']}） | **{skill_res['avg_score_on_good']} / {skill_res['avg_score_on_ugly']}（差 {skill_res['score_gap']}）** | 分差越大越敏锐 | - |")
        lines.append(f"| 规则自相矛盾违例数 | {len(base_res['rule_violations'])} | **{len(skill_res['rule_violations'])}** | 必须 = 0 | {vio_ok} |")
    else:
        lines.append("| 指标 | 加载本 Skill | 验收硬线 | 达标状态 |")
        lines.append("| --- | --- | --- | --- |")
        lines.append(f"| 美丑二分类准确率 | **{skill_res['accuracy_pct']}%** | >= 85.0% | {acc_ok} |")
        lines.append(f"| 彩虹屁误放行率（丑判好） | **{skill_res['ugly_pass_through_pct']}%** | <= 10.0% | {syc_ok} |")
        lines.append(f"| 好穿搭误杀率（好判丑） | **{skill_res['good_false_reject_pct']}%** | <= 15.0% | {rej_ok} |")
        if skill_res["redline_recall_pct"] is not None:
            rec_ok = ok_mark if skill_res["redline_recall_pct"] >= 75.0 else no_mark
            lines.append(f"| 核心红线命中率 | **{skill_res['redline_recall_pct']}%** | >= 75.0% | {rec_ok} |")
        lines.append(f"| 好看均分 / 翻车均分（分差） | **{skill_res['avg_score_on_good']} / {skill_res['avg_score_on_ugly']}（差 {skill_res['score_gap']}）** | 分差越大越敏锐 | - |")
        lines.append(f"| 规则自相矛盾违例数 | **{len(skill_res['rule_violations'])}** | 必须 = 0 | {vio_ok} |")

    lines.extend([
        "",
        "## 二、分身型与分场景准确率",
        "",
        "| 维度 | 分类 | 样本数 | 本 Skill 准确率 |",
        "| --- | --- | --- | --- |",
    ])
    for b, st in skill_res["by_body_type"].items():
        lines.append(f"| 身型 | {b} 型 | {st['total']} | {st['accuracy_pct']}% ({st['correct']}/{st['total']}) |")
    for s, st in skill_res["by_scene"].items():
        lines.append(f"| 场景 | {s} | {st['total']} | {st['accuracy_pct']}% ({st['correct']}/{st['total']}) |")

    if skill_res["rule_violations"]:
        lines.extend(["", "## 三、规则一致性违例（必须排查）"])
        for v in skill_res["rule_violations"]:
            lines.append(f"- {v}")

    return "\n".join(lines) + "\n"


def check_release_hygiene(root: Path) -> int:
    """Verify no copyrighted media, base64 images, caches, or private files leak on public release."""
    root = root.resolve()
    if not (root / "SKILL.md").exists():
        print(f"[FAIL] {root} does not look like a Skill root (SKILL.md missing).")
        return 1

    issues: list[str] = []
    local_warnings: list[str] = []

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel.startswith(".git/"):
            continue

        if "__pycache__/" in rel or path.suffix.lower() in {".pyc", ".pyo"}:
            local_warnings.append(f"Python cache artifact (remove before ZIP share): {rel}")
            continue

        in_local_only = any(rel.startswith(prefix + "/") for prefix in LOCAL_ONLY_DIRS)
        if in_local_only:
            if path.name != ".gitkeep":
                local_warnings.append(f"Local-only private/eval file (gitignored, exclude if manually zipping): {rel}")
            continue

        if path.suffix.lower() in DISALLOWED_PUBLISH_EXTS:
            issues.append(f"BLOCKER: Disallowed media/document file in publishable path: {rel}")
            continue

        if path.suffix.lower() in TEXT_SCAN_EXTS:
            try:
                content = path.read_text(encoding="utf-8-sig", errors="ignore")
                if BASE64_IMG_RE.search(content):
                    issues.append(f"BLOCKER: Embedded base64 image data found in publishable text file: {rel}")
            except Exception:
                pass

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

    print("[HYGIENE PASSED] Zero copyrighted media, embedded base64 images, or private leaks in publishable Skill paths.")
    if local_warnings:
        print("[NOTE] Local-only/cache files detected (clean or exclude before manual ZIP packaging):")
        for w in local_warnings:
            print(" -", w)
    return 0


def main() -> int:
    utf8_ok = configure_stdout_utf8()

    parser = argparse.ArgumentParser(description="Score Asian Fashion Aesthetic blind benchmarks or check release hygiene.")
    parser.add_argument("--dataset", type=Path, help="Path to ground-truth dataset JSON")
    parser.add_argument("--baseline", type=Path, help="Optional path to raw AI baseline predictions JSON")
    parser.add_argument("--skill", type=Path, help="Path to fashion-aesthetic-judge predictions JSON")
    parser.add_argument("--out-md", type=Path, help="Optional Markdown report output path")
    parser.add_argument("--out-json", type=Path, help="Optional JSON summary output path")
    parser.add_argument("--check-hygiene", type=Path, help="Check Skill directory for copyright/privacy leaks before sharing")
    args = parser.parse_args()

    if args.check_hygiene is not None:
        return check_release_hygiene(args.check_hygiene)

    if not args.dataset or not args.skill:
        parser.error("Provide --dataset and --skill (or use --check-hygiene <dir>).")

    cases = validate_dataset(load_json(args.dataset))
    skill_preds = index_predictions(load_json(args.skill), "skill")
    skill_res = evaluate_run(cases, skill_preds, "fashion-aesthetic-judge")

    base_res = None
    if args.baseline:
        base_preds = index_predictions(load_json(args.baseline), "baseline")
        base_res = evaluate_run(cases, base_preds, "baseline_raw_ai")

    md_console = render_markdown(skill_res, base_res, use_emoji=utf8_ok)
    print(md_console)

    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(render_markdown(skill_res, base_res, use_emoji=True), encoding="utf-8")
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(
            json.dumps({"skill": skill_res, "baseline": base_res}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
