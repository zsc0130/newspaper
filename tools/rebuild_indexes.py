#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from publish_lib import ENGINE_ROOT, rebuild_indexes, run_quartz_build


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Rebuild generated latest/archive/tag/section/featured indexes."
    )
    parser.add_argument("--build", action="store_true", help="Also run Quartz build after rebuilding")
    parser.add_argument(
        "--site-root",
        default=None,
        help="Site root to rebuild. Defaults to the engine workspace.",
    )
    args = parser.parse_args()
    site_root = None
    if args.site_root:
        site_root = Path(args.site_root)
        if not site_root.is_absolute():
            site_root = (ENGINE_ROOT / site_root).resolve()

    try:
        indexes = rebuild_indexes(site_root=site_root)
        result = {"ok": True, "generated": indexes}

        if args.build:
            build_result = run_quartz_build(site_root=site_root)
            result["build"] = build_result
            result["ok"] = build_result.get("success", False)

        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("ok") else 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
