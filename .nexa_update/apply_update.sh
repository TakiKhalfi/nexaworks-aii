#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd)"
PACKAGE_DIR="$(cd "$(dirname "$0")" && pwd)"
PAYLOAD="$PACKAGE_DIR/payload"
required=("ai_provider.py" "worker_engine.py" "app.py" "tests/test_phase0.py" "tests/test_phase2.py" "tests/test_worker_safety.py")
for f in "${required[@]}"; do
  if [[ ! -f "$PAYLOAD/$f" ]]; then
    echo "ملف التحديث غير موجود داخل الحزمة: $f" >&2
    exit 1
  fi
done
stamp="$(date +%Y%m%d-%H%M%S)"
backup="$ROOT/backups/nexa-update-$stamp"
mkdir -p "$backup"
for f in "${required[@]}"; do
  if [[ -f "$ROOT/$f" ]]; then
    mkdir -p "$backup/$(dirname "$f")"
    cp -p "$ROOT/$f" "$backup/$f"
  fi
done
for f in "${required[@]}"; do
  mkdir -p "$ROOT/$(dirname "$f")"
  cp -p "$PAYLOAD/$f" "$ROOT/$f"
done
echo "تم تطبيق التحديث. النسخة الاحتياطية الأصلية محفوظة في: $backup"
echo "شغّل الآن: python -m pytest tests/ -q"
