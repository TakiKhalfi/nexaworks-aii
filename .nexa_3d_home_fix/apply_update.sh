#!/usr/bin/env bash
set -euo pipefail
ROOT="$(pwd)"
if [[ ! -f "$ROOT/app.py" || ! -f "$ROOT/static/company_3d.html" ]]; then
  echo "لم أجد app.py أو static/company_3d.html. أوقف التحديث دون تغيير." >&2
  exit 1
fi
python - <<'PY'
from pathlib import Path
import re, shutil, datetime
root=Path.cwd()
app=root/'app.py'
text=app.read_text(encoding='utf-8')
pattern=r'@app\.get\("/",\s*response_class=HTMLResponse\)\s*def home\(\):\s*return HTMLResponse\(PAGE\)'
if re.search(pattern,text) is None:
    if 'def home():' in text and 'static" / "company_3d.html' in text:
        print('الصفحة الرئيسية مضبوطة مسبقاً على 3D؛ لا حاجة لتعديل app.py.')
    else:
        raise SystemExit('لم أتعرف على مقطع الصفحة الرئيسية المتوقع. لم يتم تعديل أي ملف.')
else:
    stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    backup=root/'backups'/f'nexa-3d-home-{stamp}'
    backup.mkdir(parents=True,exist_ok=True)
    shutil.copy2(app,backup/'app.py')
    replacement='''@app.get("/", include_in_schema=False)\ndef home():\n    # افتح المقر الافتراضي ثلاثي الأبعاد كواجهة الشركة الرئيسية\n    return _NexaFileResponse(_NexaPath(__file__).parent / "static" / "company_3d.html")\n\n\n@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)\ndef dashboard_page():\n    # احتفظ بلوحة الإدارة القديمة كرابط مستقل\n    return HTMLResponse(PAGE)'''
    app.write_text(re.sub(pattern,replacement,text,count=1),encoding='utf-8')
    print(f'تم تحويل الصفحة الرئيسية إلى مقر 3D. النسخة الاحتياطية: {backup}')
PY
python -m py_compile app.py
python - <<'PY'
from fastapi.testclient import TestClient
from app import app
c=TestClient(app)
r=c.get('/')
assert r.status_code==200, r.status_code
assert 'NEXAWORKS AI' in r.text and 'THREE' not in r.text[:500]
assert 'VIRTUAL CORPORATE HEADQUARTERS' in r.text
r2=c.get('/dashboard')
assert r2.status_code==200, r2.status_code
assert 'Executive Overview' in r2.text
print('نجح اختبار الصفحة الرئيسية 3D والاحتفاظ بلوحة الإدارة /dashboard.')
PY
