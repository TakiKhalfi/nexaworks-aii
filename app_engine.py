import sqlite3
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import HTMLResponse

DB = Path(__file__).with_name("company.db")
DEPARTMENTS = ["CEO", "R&D", "CTO", "CMO", "SALES", "CFO"]

def db_connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def register(app):
    with db_connect() as db:
        db.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            report_type TEXT NOT NULL DEFAULT 'DEMO',
            source TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)

    @app.get("/api/engine/status")
    def engine_status():
        with db_connect() as db:
            result = []
            for name in DEPARTMENTS:
                row = db.execute("""
                    SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN status='PENDING' THEN 1 ELSE 0 END) AS pending,
                    SUM(CASE WHEN status='IN_PROGRESS' THEN 1 ELSE 0 END) AS active,
                    SUM(CASE WHEN status='COMPLETED' THEN 1 ELSE 0 END) AS completed
                    FROM tasks WHERE department=?
                """, (name,)).fetchone()
                result.append({"department": name, **dict(row)})
            reports = db.execute(
                "SELECT * FROM reports ORDER BY id DESC LIMIT 20"
            ).fetchall()
            return {
                "departments": result,
                "reports": [dict(x) for x in reports],
                "ai_connection": "NOT CONNECTED"
            }

    @app.post("/api/engine/reports")
    def create_report(data: dict):
        department = str(data.get("department", "")).strip()
        title = str(data.get("title", "")).strip()
        content = str(data.get("content", "")).strip()
        report_type = str(data.get("report_type", "DEMO")).upper()
        source = str(data.get("source", "")).strip()

        if department not in DEPARTMENTS:
            raise HTTPException(400, "قسم غير صالح")
        if not title or not content:
            raise HTTPException(400, "العنوان والمحتوى مطلوبان")
        if report_type not in ["REAL", "DEMO"]:
            raise HTTPException(400, "نوع التقرير غير صالح")
        if report_type == "REAL" and not source:
            raise HTTPException(400, "أدخل مصدر التقرير الحقيقي")

        with db_connect() as db:
            cur = db.execute("""
                INSERT INTO reports
                (department,title,content,report_type,source)
                VALUES(?,?,?,?,?)
            """, (department,title,content,report_type,source))
            db.execute("""
                INSERT INTO audit_log(action,details,created_at)
                VALUES(?,?,CURRENT_TIMESTAMP)
            """, ("REPORT_CREATED", f"{department}: {title} [{report_type}]"))
            return {"ok": True, "report_id": cur.lastrowid}

    @app.get("/engine", response_class=HTMLResponse)
    def engine_page():
        return HTMLResponse("""<!doctype html>
<html lang="ar" dir="rtl">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NexaWorks Engine</title>
<style>
body{background:#101827;color:#edf2f7;font-family:Arial;margin:0}
header{background:#172438;padding:22px}h1,h2{color:#70d6c3}
main{max-width:1100px;margin:auto;padding:20px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
.card{background:#1b2a40;border:1px solid #34445b;border-radius:12px;padding:15px;margin-bottom:12px}
input,select,textarea,button{padding:11px;margin:5px 0;border-radius:7px;border:0;max-width:100%}
input,select,textarea{background:#edf2f7}button{background:#168b79;color:white;cursor:pointer}
a{color:#70d6c3}.muted{color:#aab8ca;font-size:13px}
</style></head>
<body>
<header><h1>NexaWorks AI — Engine</h1>
<div>محرك متابعة الأقسام والتقارير</div>
<p class="muted">الاتصال بالذكاء الاصطناعي: NOT CONNECTED</p></header>
<main>
<h2>حالة الأقسام</h2><div class="grid" id="departments"></div>
<div class="card"><h2>إنشاء تقرير</h2>
<select id="department">
<option>CEO</option><option>R&D</option><option>CTO</option>
<option>CMO</option><option>SALES</option><option>CFO</option>
</select><br>
<input id="title" placeholder="عنوان التقرير" style="width:95%"><br>
<textarea id="content" placeholder="محتوى التقرير" style="width:95%;height:90px"></textarea><br>
<select id="type"><option value="DEMO">DEMO — تجريبي</option><option value="REAL">REAL — حقيقي</option></select><br>
<input id="source" placeholder="مصدر التقرير (مطلوب لـ REAL)" style="width:95%"><br>
<button onclick="saveReport()">حفظ التقرير</button>
</div>
<div class="card"><h2>التقارير</h2><div id="reports"></div></div>
<p><a href="/owner">العودة إلى لوحة المالك ←</a></p>
<button onclick="load()">تحديث البيانات</button>
</main>
<script>
async function load(){
 const r=await fetch('/api/engine/status');
 const d=await r.json();
 document.getElementById('departments').innerHTML=d.departments.map(x=>
 `<div class="card"><h2>${x.department}</h2>
 <p>إجمالي المهام: ${x.total||0}</p>
 <p>معلقة: ${x.pending||0}</p>
 <p>قيد التنفيذ: ${x.active||0}</p>
 <p>مكتملة: ${x.completed||0}</p></div>`).join('');
 document.getElementById('reports').innerHTML=d.reports.map(x=>
 `<div class="card"><b>${x.title}</b> — ${x.department}
 <p>${x.content}</p><small>${x.report_type} | ${x.source||'لا يوجد مصدر'}</small></div>`
 ).join('')||'لا توجد تقارير بعد';
}
async function saveReport(){
 const data={
 department:document.getElementById('department').value,
 title:document.getElementById('title').value,
 content:document.getElementById('content').value,
 report_type:document.getElementById('type').value,
 source:document.getElementById('source').value
 };
 const r=await fetch('/api/engine/reports',{method:'POST',
 headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 const d=await r.json();
 if(!r.ok){alert(d.detail||'حدث خطأ');return}
 alert('تم حفظ التقرير');
 document.getElementById('title').value='';
 document.getElementById('content').value='';
 document.getElementById('source').value='';
 load();
}
load();
</script></body></html>""")
