#!/usr/bin/env python3
"""
Allowlist-based release ZIP packager for fashion-aesthetic-judge.
Builds a clean ZIP containing ONLY RELEASE_ALLOWLIST entries, then runs score_eval.py --check-zip.
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_eval import RELEASE_ALLOWLIST, check_release_hygiene, check_release_zip  # noqa: E402


def build_zip(root: Path, out_zip: Path, skip_hygiene: bool = False) -> int:
    root = root.resolve()
    out_zip = out_zip.resolve()

    if not skip_hygiene:
        rc = check_release_hygiene(root)
        if rc != 0:
            print("[BUILD ABORTED] Worktree hygiene check failed.")
            return rc

    missing = [rel for rel in RELEASE_ALLOWLIST if not (root / rel).is_file()]
    if missing:
        print("[BUILD ABORTED] Missing allowlisted files:")
        for m in missing:
            print(" -", m)
        return 1

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    if out_zip.exists():
        out_zip.unlink()

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in RELEASE_ALLOWLIST:
            src = root / rel
            zf.write(src, arcname=f"fashion-aesthetic-judge/{rel}")

    print(f"[ZIP BUILT] {out_zip} ({len(RELEASE_ALLOWLIST)} files, {out_zip.stat().st_size} bytes)")
    return check_release_zip(out_zip)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build allowlist-verified release ZIP for fashion-aesthetic-judge.")
    parser.add_argument("--root", type=Path, default=Path("."), help="Skill repository root directory")
    parser.add_argument("--out", type=Path, required=True, help="Output ZIP file path")
    parser.add_argument("--skip-hygiene", action="store_true", help="Skip worktree check (still runs --check-zip on output)")
    args = parser.parse_args()
    return build_zip(args.root, args.out, skip_hygiene=args.skip_hygiene)


if __name__ == "__main__":
    sys.exit(main())
