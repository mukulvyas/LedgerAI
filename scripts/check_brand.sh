#!/usr/bin/env bash
set -euo pipefail

# Fails if the legacy product name appears anywhere outside design/stitch_raw/
# and the single allowed reference in design/SCREEN_INDEX.md.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

python3 - << 'PYEOF'
import os
import re
import sys

PATTERN = re.compile(r'bolbahi|bol[\s_-]?bahi|bol[\s_-]?bhai|बोलबही|बोल-बही', re.IGNORECASE)
SKIP_DIRS = {'.git', 'node_modules', '.venv', '__pycache__', 'dist', '.pytest_cache', '.mypy_cache'}

violations = []
allowed_seen = 0

for root, dirs, files in os.walk('.'):
    rel_root = root[2:] if root.startswith('./') else root
    if rel_root == 'design/stitch_raw' or rel_root.startswith('design/stitch_raw/'):
        dirs[:] = []
        continue
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]

    for fn in files:
        path = os.path.join(rel_root, fn) if rel_root != '.' else fn
        if path == 'scripts/check_brand.sh':
            continue
        try:
            with open(path, 'r', encoding='utf-8') as f:
                for lineno, line in enumerate(f, 1):
                    if PATTERN.search(line):
                        if path == 'design/SCREEN_INDEX.md' and 'BolBahi Voice Ledger App Main' in line:
                            allowed_seen += 1
                            if allowed_seen == 1:
                                continue
                        violations.append(f"{path}:{lineno}: {line.strip()[:120]}")
        except (UnicodeDecodeError, IsADirectoryError):
            continue

if violations:
    print("ERROR: Legacy brand references found outside design/stitch_raw/ and SCREEN_INDEX.md:")
    for v in violations:
        print(" ", v)
    sys.exit(1)

print(f"OK: Brand check passed ({allowed_seen} allowed Stitch project reference in design/SCREEN_INDEX.md).")
PYEOF
