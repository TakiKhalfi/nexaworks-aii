#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd)"
PACKAGE_DIR="$(cd "$(dirname "$0")" && pwd)"
PAYLOAD="$PACKAGE_DIR/payload"
required=("app.py" "database.py" "tests/test_business_opportunities_hunter.py")
for f in "${required[@]}"; do
  if [[ ! -f "$PAYLOAD/$f" ]]; then
    echo "ملف التحديث غير موجود داخل الحزمة: $f" >&2
    exit 1
  fi
done
stamp="$(date +%Y%m%d-%H%M%S)"
backup="$ROOT/backups/nexa-hunter-$stamp"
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
echo "تم تثبيت Business Opportunities Hunter (مرحلة الاكتشاف الأولي)."
echo "النسخة الاحتياطية: $backup"
echo "اختبر الآن: python -m pytest tests/ -q"
