#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: ./publish_newspaper.sh <markdown_file> [section] [tag1,tag2] [extra publish args]"
  exit 1
fi

INPUT_FILE="$1"
SECTION="${2:-notes}"
TAGS="${3:-}"

shift || true
if [[ $# -gt 0 ]]; then shift || true; fi
if [[ $# -gt 0 ]]; then shift || true; fi

python3 tools/publish_from_md.py \
  --input "$INPUT_FILE" \
  --section "$SECTION" \
  --tags "$TAGS" \
  "$@"
