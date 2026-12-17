import sqlite3
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

DB = "company.db"

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def register(app):
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS market_products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            status TEXT DEFAULT 'قيد الدراسة',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS market_opportunities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            market TEXT DEFAULT '',
            score INTEGER DEFAULT 0,
            status TEXT DEFAULT 'فكرة جديدة',
            department TEXT DEFAULT 'R&D',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """)

    class Product(BaseModel):
        name: str
        description: str = ""

    class Opportunity(BaseModel):
        title: str
        description: str = ""
        market: str = ""
        score: int = 0

    @app.get("/api/products")
    def products():
        with connect() as con:
            return [dict(x) for x in con.execute(
                "SELECT * FROM market_products ORDER BY id DESC"
            )]

    @app.post("/api/products")
    def add_product(item: Product):
        with connect() as con:
            con.execute(
                "INSERT INTO market_products(name,description) VALUES(?,?)",
                (item.name, item.description)
            )
        return {"success": True, "message": "تمت إضافة المنتج"}

    @app.post("/api/opportunities")
    def add_opportunity(item: Opportunity):
        if not 0 <= item.score <= 100:
            raise HTTPException(400, "التقييم يجب أن يكون بين 0 و100")
        with connect() as con:
            con.execute("""
                INSERT INTO market_opportunities
                (title,description,market,score,department)
                VALUES(?,?,?,?, 'R&D')
            """, (item.title, item.description, item.market, item.score))
        return {"success": True, "message": "تم تسجيل الفرصة وربطها بقسم R&D"}

    @app.get("/api/opportunities")
    def opportunities():
        with connect() as con:
            return [dict(x) for x in con.execute(
                "SELECT * FROM market_opportunities ORDER BY id DESC"
            )]

    @app.patch("/api/opportunities/{item_id}")
    def update_opportunity(item_id: int, status: str):
        allowed = [
            "فكرة جديدة", "قيد الدراسة", "مقبولة",
            "قيد التطوير", "مكتملة", "مرفوضة"
        ]
        if status not in allowed:
            raise HTTPException(400, "حالة غير صحيحة")
        with connect() as con:
            cur = con.execute(
                "UPDATE market_opportunities SET status=? WHERE id=?",
                (status, item_id)
            )
            if cur.rowcount == 0:
                raise HTTPException(404, "الفرصة غير موجودة")
        return {"success": True}

    @app.get("/market", response_class=HTMLResponse)
    def market_page():
        return HTMLResponse("""
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NexaWorks AI - السوق والمنتجات</title>
<style>
body{font-family:Arial;background:#101827;color:white;margin:0;padding:20px}
h1{color:#55d6a3}h2{color:#8ab4ff}
section{background:#1d2a3d;padding:18px;margin:15px 0;border-radius:12px}
input,textarea,select,button{padding:11px;margin:5px;border-radius:7px;border:0;max-width:95%}
input,textarea,select{background:#eaf0f7}
button{background:#168b68;color:white;cursor:pointer}
.card{background:#293950;padding:12px;margin:10px 0;border-radius:8px}
small{color:#b8c8dc}
</style>
</head>
<body>
<h1>NexaWorks AI</h1>
<p>إدارة المنتجات والفرص السوقية — قسم البحث والتطوير R&D</p>

<section>
<h2>إضافة منتج</h2>
<input id="pname" placeholder="اسم المنتج">
<br>
<textarea id="pdesc" placeholder="وصف المنتج"></textarea>
<br>
<button onclick="addProduct()">إضافة المنتج</button>
<div id="products"></div>
</section>

<section>
<h2>تسجيل فرصة سوقية أو فكرة مشروع</h2>
<input id="otitle" placeholder="عنوان الفكرة">
<br>
<input id="omarket" placeholder="السوق المستهدف">
<br>
<textarea id="odesc" placeholder="وصف الفكرة والفرصة"></textarea>
<br>
<label>تقييم الفكرة من 100:</label>
<input id="oscore" type="number" min="0" max="100" value="50">
<br>
<button onclick="addOpportunity()">تسجيل وربط بقسم R&D</button>
<div id="opportunities"></div>
</section>

<script>
async function load(){
 let p=await fetch('/api/products').then(r=>r.json());
 document.getElementById('products').innerHTML='<h3>المنتجات المسجلة: '+p.length+'</h3>'+
 p.map(x=>`<div class="card"><b>${x.name}</b><p>${x.description}</p><small>${x.status}</small></div>`).join('');

 let o=await fetch('/api/opportunities').then(r=>r.json());
 document.getElementById('opportunities').innerHTML='<h3>الفرص المسجلة: '+o.length+'</h3>'+
 o.map(x=>`<div class="card">
 <b>${x.title}</b><p>${x.description}</p>
 <p>السوق: ${x.market} | التقييم: ${x.score}/100</p>
 <p>القسم المسؤول: ${x.department}</p>
 <p>الحالة: <select onchange="changeStatus(${x.id},this.value)">
 ${["فكرة جديدة","قيد الدراسة","مقبولة","قيد التطوير","مكتملة","مرفوضة"].map(s=>`<option ${s===x.status?'selected':''}>${s}</option>`).join('')}
 </select></p></div>`).join('');
}
async function addProduct(){
 let name=document.getElementById('pname').value.trim();
 if(!name)return alert('أدخل اسم المنتج');
 let r=await fetch('/api/products',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,description:document.getElementById('pdesc').value})});
 if(r.ok){document.getElementById('pname').value='';document.getElementById('pdesc').value='';load();}
}
async function addOpportunity(){
 let title=document.getElementById('otitle').value.trim();
 let score=Number(document.getElementById('oscore').value);
 if(!title)return alert('أدخل عنوان الفكرة');
 if(score<0||score>100)return alert('التقييم يجب أن يكون بين 0 و100');
 let data={title,market:document.getElementById('omarket').value,description:document.getElementById('odesc').value,score};
 let r=await fetch('/api/opportunities',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 if(r.ok){document.getElementById('otitle').value='';document.getElementById('omarket').value='';document.getElementById('odesc').value='';load();}
}
async function changeStatus(id,status){
 await fetch('/api/opportunities/'+id+'?status='+encodeURIComponent(status),{method:'PATCH'});
 load();
}
load();
</script>
</body>
</html>
""")
