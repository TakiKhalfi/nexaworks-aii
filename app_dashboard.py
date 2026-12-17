import sqlite3
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import HTMLResponse

DB = Path(__file__).with_name("company.db")
DEPARTMENTS = ["CEO", "R&D", "CTO", "CMO", "SALES", "CFO"]

def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db

def register(app):

    @app.get("/api/owner/summary")
    def owner_summary():
        with connect() as db:
            return {
                "departments": [dict(x) for x in db.execute("""SELECT * FROM departments
                WHERE deleted_at IS NULL
                AND name IN ('CEO','R&D','CTO','CMO','SALES','CFO')
                ORDER BY id""")],
                "tasks": [dict(x) for x in db.execute("SELECT * FROM tasks ORDER BY id DESC LIMIT 30")],
                "messages": [dict(x) for x in db.execute("SELECT * FROM messages ORDER BY id DESC LIMIT 20")],
                "approvals": [dict(x) for x in db.execute("SELECT * FROM approvals ORDER BY id DESC LIMIT 20")],
                "products": db.execute("SELECT COUNT(*) FROM market_products").fetchone()[0],
                "opportunities": db.execute("SELECT COUNT(*) FROM market_opportunities").fetchone()[0],
                "pending": db.execute("SELECT COUNT(*) FROM approvals WHERE status='PENDING'").fetchone()[0],
                "ai_status": "NOT CONNECTED"
            }

    @app.post("/api/owner/tasks")
    def create_task(data: dict):
        department = str(data.get("department","")).strip()
        title = str(data.get("title","")).strip()
        if department not in DEPARTMENTS or not title:
            raise HTTPException(400, "بيانات المهمة غير صحيحة")
        with connect() as db:
            db.execute("INSERT INTO tasks(department,title,status,created_at) VALUES(?,?,?,CURRENT_TIMESTAMP)",
                       (department,title,"PENDING"))
            db.execute("INSERT INTO audit_log(action,details,created_at) VALUES(?,?,CURRENT_TIMESTAMP)",
                       ("TASK_CREATED", department + ": " + title))
        return {"ok": True}

    @app.post("/api/owner/messages")
    def create_message(data: dict):
        department = str(data.get("department","")).strip()
        message = str(data.get("message","")).strip()
        if department not in DEPARTMENTS or not message:
            raise HTTPException(400, "بيانات الرسالة غير صحيحة")
        with connect() as db:
            db.execute("INSERT INTO messages(department,message,created_at) VALUES(?,?,CURRENT_TIMESTAMP)",
                       (department,message))
            db.execute("INSERT INTO audit_log(action,details,created_at) VALUES(?,?,CURRENT_TIMESTAMP)",
                       ("MESSAGE_CREATED", department + ": " + message))
        return {"ok": True}

    @app.patch("/api/owner/tasks/{task_id}")
    def update_task(task_id: int, data: dict):
        status = str(data.get("status",""))
        if status not in ["PENDING","IN_PROGRESS","COMPLETED","CANCELLED"]:
            raise HTTPException(400, "حالة غير صحيحة")
        with connect() as db:
            cur = db.execute("UPDATE tasks SET status=? WHERE id=?", (status,task_id))
            if not cur.rowcount:
                raise HTTPException(404, "المهمة غير موجودة")
            db.execute("INSERT INTO audit_log(action,details,created_at) VALUES(?,?,CURRENT_TIMESTAMP)",
                       ("TASK_UPDATED", f"{task_id}: {status}"))
        return {"ok": True}

    @app.get("/owner", response_class=HTMLResponse)
    def owner_page():
        return HTMLResponse("""<!doctype html>
<html lang="ar" dir="rtl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NexaWorks AI | OWNER</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101827;color:#edf2f7;font-family:Arial,sans-serif}
header{padding:22px;background:#172438;border-bottom:1px solid #34445b}
h1{margin:0 0 8px;color:#70d6c3}main{max-width:1100px;margin:auto;padding:20px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px}
.card{background:#1b2a40;border:1px solid #34445b;border-radius:12px;padding:16px;margin-bottom:12px}
.num{font-size:27px;color:#70d6c3;font-weight:bold}.muted{color:#aab8ca;font-size:13px}
h2{font-size:19px;color:#70d6c3}input,select,button{padding:12px;border-radius:8px;border:0;margin:5px 0;font-size:14px}
input,select{background:#edf2f7;max-width:100%}button{background:#168b79;color:white;cursor:pointer}
a{color:#70d6c3}li{padding:8px;border-bottom:1px solid #34445b}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.status{color:#f5cf75}section{margin-top:24px}
</style>
<header><h1>NexaWorks AI</h1><div>لوحة المالك OWNER | مركز مراقبة الشركة</div>
<p class="muted">حالة الذكاء الاصطناعي: NOT CONNECTED — التقارير المعروضة مبنية على بيانات قاعدة المشروع.</p></header>
<main>
<div class="grid" id="stats"></div>
<section class="card"><h2>الأقسام</h2><div class="grid" id="departments"></div></section>
<section class="card"><h2>إضافة مهمة</h2>
<div class="row"><select id="dep"><option>CEO</option><option>R&D</option><option>CTO</option><option>CMO</option><option>SALES</option><option>CFO</option></select>
<input id="title" placeholder="عنوان المهمة"><button onclick="addTask()">إضافة المهمة</button></div>
<h2>المهام</h2><div id="tasks"></div></section>
<section class="card"><h2>رسالة إلى قسم</h2>
<div class="row"><select id="msgdep"><option>CEO</option><option>R&D</option><option>CTO</option><option>CMO</option><option>SALES</option><option>CFO</option></select>
<input id="message" placeholder="اكتب الرسالة"><button onclick="addMessage()">إرسال</button></div>
<h2>الرسائل</h2><div id="messages"></div></section>
<section class="card"><h2>الموافقات</h2><div id="approvals"></div></section>
<section class="card"><h2>السوق والمنتجات</h2><p><a href="/market">فتح إدارة المنتجات والفرص السوقية ←</a></p></section>
<button onclick="load()">تحديث البيانات</button>
</main>
<script>
async function api(url,options={}){let r=await fetch(url,{headers:{"Content-Type":"application/json"},...options});let d=await r.json();if(!r.ok)throw Error(d.detail||"حدث خطأ");return d}
async function load(){
let d=await api("/api/owner/summary");
document.getElementById("stats").innerHTML=[
["الأقسام",d.departments.length],["المهام",d.tasks.length],["المنتجات",d.products],
["الفرص السوقية",d.opportunities],["الموافقات المعلقة",d.pending],["الذكاء الاصطناعي",d.ai_status]
].map(x=>`<div class="card"><div class="muted">${x[0]}</div><div class="num" style="font-size:${x[1].length>8?16:27}px">${x[1]}</div></div>`).join("");
document.getElementById("departments").innerHTML=d.departments.map(x=>`<div class="card"><b>${x.name}</b><p class="status">${x.status}</p></div>`).join("");
document.getElementById("tasks").innerHTML=d.tasks.map(x=>`<div class="card"><b>${x.title}</b><p>${x.department} — ${x.status}</p><select id="s${x.id}"><option>PENDING</option><option>IN_PROGRESS</option><option>COMPLETED</option><option>CANCELLED</option></select><button onclick="changeTask(${x.id})">حفظ الحالة</button></div>`).join("")||"لا توجد مهام بعد";
document.getElementById("messages").innerHTML=d.messages.map(x=>`<li><b>${x.department}:</b> ${x.message}</li>`).join("")||"لا توجد رسائل";
document.getElementById("approvals").innerHTML=d.approvals.map(x=>`<li>طلب #${x.id} — ${x.entity_type} — ${x.status}</li>`).join("")||"لا توجد موافقات";
}
async function addTask(){try{await api("/api/owner/tasks",{method:"POST",body:JSON.stringify({department:dep.value,title:title.value})});title.value="";await load()}catch(e){alert(e.message)}}
async function addMessage(){try{await api("/api/owner/messages",{method:"POST",body:JSON.stringify({department:msgdep.value,message:message.value})});message.value="";await load()}catch(e){alert(e.message)}}
async function changeTask(id){try{await api("/api/owner/tasks/"+id,{method:"PATCH",body:JSON.stringify({status:document.getElementById("s"+id).value})});await load()}catch(e){alert(e.message)}}
load().catch(e=>alert(e.message));
</script></html>""")
