import os
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from ai_provider import AIProvider, SearchProvider, AI_NOT_CONNECTED
from database import audit, migrate, transaction


DEPARTMENTS = ("CEO", "R&D", "CTO", "CMO", "SALES", "CFO")
TASK_STATES = (
    "CREATED", "ASSIGNED", "RESEARCHING", "ANALYZING",
    "EXECUTING", "REVIEWING", "COMPLETED", "FAILED",
)
app = FastAPI(title="NexaWorks AI")
provider = AIProvider()
migrate()


class TaskCreate(BaseModel):
    department: str
    title: str = Field(min_length=1, max_length=500)
    priority: int = Field(default=3, ge=1, le=5)
    deadline: Optional[str] = None
    employee_id: Optional[int] = None


class MessageCreate(BaseModel):
    department: str
    message: str = Field(min_length=1, max_length=5000)


class ReportCreate(BaseModel):
    department: str
    title: str = Field(min_length=1, max_length=500)
    objective: str = ""
    research_performed: str = ""
    sources: str = ""
    findings: str = ""
    analysis: str = ""
    recommendations: str = ""
    risks: str = ""
    results: str = ""
    next_actions: str = ""
    labels: str = ""
    report_type: str = "REAL"


class DecisionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    department: str
    evidence: str = ""
    analysis: str = ""
    alternatives: str = ""
    benefits: str = ""
    risks: str = ""
    estimated_cost: Optional[float] = None
    confidence: Optional[float] = Field(default=None, ge=0, le=1)
    recommended_action: str = ""


class FinanceCreate(BaseModel):
    kind: str
    amount: float
    currency: str = "USD"
    recorded_at: Optional[str] = None
    description: str = ""
    real_or_estimate: str = "REAL"


class OpportunityHuntRequest(BaseModel):
    query: str = Field(min_length=3, max_length=500)
    limit: int = Field(default=8, ge=1, le=20)


DEPARTMENT_ALIASES = {
    "CEO": ("CEO", "الإدارة العامة"),
    "R&D": ("R&D", "البحث والتطوير"),
    "CTO": ("CTO", "التقنية"),
    "CMO": ("CMO", "التسويق"),
    "SALES": ("SALES", "Sales", "المبيعات"),
    "CFO": ("CFO", "المالية"),
}

_DEPARTMENT_LOOKUP = {
    alias.strip().casefold(): canonical
    for canonical, aliases in DEPARTMENT_ALIASES.items()
    for alias in aliases
}

def normalize_department(name):
    if not isinstance(name, str):
        return None
    return _DEPARTMENT_LOOKUP.get(name.strip().casefold())

def valid_department(name):
    return normalize_department(name) is not None


@app.get("/api/ai/status")
def ai_status():
    return {
        "status": "CONFIGURED (not live-verified)" if provider.status()["connected"] else "AI NOT CONNECTED",
        "provider": provider.connected_provider(),
        "search": SearchProvider().status(),
    }


@app.get("/api/dashboard")
def dashboard():
    with transaction() as db:
        counts = {
            table: db.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for table in ("departments", "employees", "tasks", "reports", "decisions", "approvals")
        }
        pending = db.execute(
            "SELECT COUNT(*) FROM approvals WHERE status='PENDING'"
        ).fetchone()[0]
        demo_reports = db.execute(
            "SELECT COUNT(*) FROM reports WHERE lower(report_type)='demo'"
        ).fetchone()[0]
    return {
        "counts": counts,
        "pending_approvals": pending,
        "ai_status": provider.status(),
        "demo_reports_present": demo_reports,
    }


@app.get("/api/departments")
def get_departments():
    with transaction() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM departments WHERE deleted_at IS NULL "
            "AND name IN ('CEO','R&D','CTO','CMO','SALES','CFO') ORDER BY id"
        )]


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    status: Optional[str] = Field(default=None, max_length=30)


@app.post("/api/departments")
def create_department(data: DepartmentUpdate):
    raise HTTPException(403, "الأقسام الستة ثابتة ولا يمكن إضافة قسم جديد")


@app.patch("/api/departments/{department_id}")
def update_department(department_id: int, data: DepartmentUpdate):
    raise HTTPException(403, "الأقسام الرسمية ثابتة ولا يمكن تعديلها")


@app.delete("/api/departments/{department_id}")
def remove_department(department_id: int):
    raise HTTPException(403, "الأقسام الرسمية ثابتة ولا يمكن حذفها")


@app.get("/api/employees")
def get_employees():
    with transaction() as db:
        return [dict(row) for row in db.execute(
            "SELECT id,name,department,role,role_prompt,status FROM employees WHERE deleted_at IS NULL"
        )]


class EmployeeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    department: str
    role: str = Field(min_length=1, max_length=200)
    role_prompt: str = ""


@app.post("/api/employees")
def create_employee(data: EmployeeCreate):
    name = data.name.strip()
    role = data.role.strip()
    department = normalize_department(data.department)

    if not name or not role:
        raise HTTPException(400, "اسم الموظف والدور مطلوبان")
    if not department:
        raise HTTPException(400, "قسم غير صالح")

    with transaction() as db:
        exists = db.execute(
            "SELECT 1 FROM departments WHERE name=? AND deleted_at IS NULL LIMIT 1",
            (department,),
        ).fetchone()
        if not exists:
            raise HTTPException(404, "القسم غير موجود أو غير نشط")

        cur = db.execute(
            "INSERT INTO employees(name,department,role,role_prompt,status) VALUES(?,?,?,?,?)",
            (name, department, role, data.role_prompt, "STOPPED"),
        )
        audit(db, "owner", "EMPLOYEE_CREATED",
              f"id={cur.lastrowid} name={name} department={department}")
    return {"ok": True, "id": cur.lastrowid}


@app.post("/api/employees/{employee_id}/start")
def start_employee(employee_id: int):
    return set_employee_status(employee_id, "ACTIVE")


@app.post("/api/employees/{employee_id}/stop")
def stop_employee(employee_id: int):
    return set_employee_status(employee_id, "STOPPED")


def set_employee_status(employee_id: int, status: str):
    with transaction() as db:
        cur = db.execute(
            "UPDATE employees SET status=? WHERE id=? AND deleted_at IS NULL",
            (status, employee_id),
        )
        if not cur.rowcount:
            raise HTTPException(404, "الموظف غير موجود")
        audit(db, "owner", f"EMPLOYEE_{status}", f"id={employee_id}")
    return {"ok": True}


@app.delete("/api/employees/{employee_id}")
def remove_employee(employee_id: int):
    with transaction() as db:
        cur = db.execute(
            "UPDATE employees SET deleted_at=? WHERE id=? AND deleted_at IS NULL",
            (datetime.now().isoformat(), employee_id),
        )
        if not cur.rowcount:
            raise HTTPException(404, "الموظف غير موجود")
        audit(db, "owner", "EMPLOYEE_SOFT_DELETED", f"id={employee_id}")
    return {"ok": True}


@app.get("/api/tasks")
def get_tasks():
    with transaction() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM tasks ORDER BY id DESC LIMIT 500"
        )]


@app.post("/api/tasks")
def create_task(data: TaskCreate):
    department = normalize_department(data.department)
    if not department:
        raise HTTPException(400, "قسم غير صالح")

    with transaction() as db:
        if not db.execute(
            "SELECT 1 FROM departments WHERE name=? AND deleted_at IS NULL LIMIT 1",
            (department,),
        ).fetchone():
            raise HTTPException(404, "القسم غير موجود أو غير نشط")

        if data.employee_id is not None:
            employee = db.execute(
                "SELECT department, deleted_at FROM employees WHERE id=?",
                (data.employee_id,),
            ).fetchone()
            if not employee or employee[1] is not None:
                raise HTTPException(404, "الموظف غير موجود")
            if normalize_department(employee[0]) != department:
                raise HTTPException(409, "الموظف لا ينتمي إلى قسم المهمة")

        cur = db.execute(
            """INSERT INTO tasks(department,title,status,created_at,priority,deadline,assigned_employee_id)
               VALUES(?,?,?,?,?,?,?)""",
            (department, data.title.strip(), "CREATED",
             datetime.now().isoformat(), data.priority, data.deadline, data.employee_id),
        )
        audit(db, "owner", "TASK_CREATED",
              f"id={cur.lastrowid} title={data.title} department={department}")
        return {"ok": True, "id": cur.lastrowid}


@app.patch("/api/tasks/{task_id}/transition")
def transition_task(task_id: int, status: str, lock_owner: str = "api"):
    if status not in TASK_STATES:
        raise HTTPException(400, "حالة غير صالحة")
    with transaction() as db:
        task = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not task:
            raise HTTPException(404, "المهمة غير موجودة")
        if task["lock_owner"] and task["lock_owner"] != lock_owner:
            raise HTTPException(409, "المهمة قيد التنفيذ بواسطة قفل آخر")
        blocked = db.execute("""
            SELECT COUNT(*) FROM task_dependencies td
            JOIN tasks t ON t.id=td.depends_on_task_id
            WHERE td.task_id=? AND t.status!='COMPLETED'
        """, (task_id,)).fetchone()[0]
        if blocked and status not in ("CREATED", "FAILED"):
            raise HTTPException(409, "المهمة محظورة حتى اكتمال الاعتماديات")
        cur = db.execute(
            "UPDATE tasks SET status=?, lock_owner=? WHERE id=?",
            (status, lock_owner if status not in ("COMPLETED", "FAILED") else None, task_id),
        )
        audit(db, lock_owner, "TASK_TRANSITION", f"id={task_id} status={status}")
    return {"ok": True}


@app.post("/api/tasks/{task_id}/dependencies/{depends_on_id}")
def add_dependency(task_id: int, depends_on_id: int):
    if task_id == depends_on_id:
        raise HTTPException(400, "لا يمكن الاعتماد على المهمة نفسها")
    with transaction() as db:
        if not db.execute("SELECT 1 FROM tasks WHERE id IN (?,?)", (task_id, depends_on_id)).fetchone():
            raise HTTPException(404, "المهمة غير موجودة")
        db.execute(
            "INSERT OR IGNORE INTO task_dependencies(task_id,depends_on_task_id) VALUES(?,?)",
            (task_id, depends_on_id),
        )
        audit(db, "owner", "TASK_DEPENDENCY_ADDED", f"task={task_id} depends_on={depends_on_id}")
    return {"ok": True}


@app.get("/api/reports")
def get_reports():
    with transaction() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM reports WHERE lower(report_type)!='demo' ORDER BY id DESC LIMIT 200"
        )]


@app.post("/api/reports")
def create_report(data: ReportCreate):
    department = normalize_department(data.department)
    if not department:
        raise HTTPException(400, "قسم غير صالح")
    if data.report_type not in ("REAL", "ESTIMATE"):
        raise HTTPException(400, "نوع التقرير يجب أن يكون REAL أو ESTIMATE")
    with transaction() as db:
        cur = db.execute(
            """INSERT INTO reports(department,title,objective,research_performed,sources,
               findings,analysis,recommendations,risks,results,next_actions,
               fact_assumption_estimate,report_type)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (department, data.title, data.objective, data.research_performed,
             data.sources, data.findings, data.analysis, data.recommendations,
             data.risks, data.results, data.next_actions, data.labels, data.report_type),
        )
        audit(db, "owner", "REPORT_CREATED", f"id={cur.lastrowid} title={data.title}")
    return {"ok": True, "id": cur.lastrowid}


@app.post("/api/decisions")
def create_decision(data: DecisionCreate):
    department = normalize_department(data.department)
    if not department:
        raise HTTPException(400, "قسم غير صالح")
    with transaction() as db:
        cur = db.execute(
            """INSERT INTO decisions(title,department,evidence,analysis,alternatives,benefits,risks,
               estimated_cost,confidence,recommended_action,approval_status)
               VALUES(?,?,?,?,?,?,?,?,?,?, 'PENDING')""",
            (data.title, department, data.evidence, data.analysis, data.alternatives,
             data.benefits, data.risks, data.estimated_cost, data.confidence, data.recommended_action),
        )
        db.execute(
            "INSERT INTO approvals(entity_type,entity_id,status,requested_by,reason,requested_at) "
            "VALUES('decision',?, 'PENDING','owner',?,?)",
            (cur.lastrowid, data.recommended_action, datetime.now().isoformat()),
        )
        audit(db, "owner", "DECISION_CREATED", f"id={cur.lastrowid} title={data.title}", approval_required="YES")
    return {"ok": True, "id": cur.lastrowid}


@app.get("/api/decisions")
def get_decisions():
    with transaction() as db:
        return [dict(row) for row in db.execute("SELECT * FROM decisions ORDER BY id DESC")]


@app.post("/api/decisions/{decision_id}/approve")
def approve_decision(decision_id: int):
    with transaction() as db:
        row = db.execute("SELECT id FROM decisions WHERE id=?", (decision_id,)).fetchone()
        if not row:
            raise HTTPException(404, "القرار غير موجود")
        db.execute(
            "UPDATE decisions SET approval_status='APPROVED' WHERE id=?", (decision_id,)
        )
        db.execute(
            "UPDATE approvals SET status='APPROVED',reviewed_by='owner',executed_at=? "
            "WHERE entity_type='decision' AND entity_id=?",
            (datetime.now().isoformat(), decision_id),
        )
        audit(db, "owner", "DECISION_APPROVED", f"id={decision_id}", approval_required="YES")
    return {"ok": True}


@app.post("/api/decisions/{decision_id}/reject")
def reject_decision(decision_id: int, reason: str = ""):
    with transaction() as db:
        cur = db.execute(
            "UPDATE decisions SET approval_status='REJECTED' WHERE id=?", (decision_id,)
        )
        if not cur.rowcount:
            raise HTTPException(404, "القرار غير موجود")
        db.execute(
            "UPDATE approvals SET status='REJECTED',reviewed_by='owner',reason=? "
            "WHERE entity_type='decision' AND entity_id=?",
            (reason, decision_id),
        )
        audit(db, "owner", "DECISION_REJECTED", f"id={decision_id}", approval_required="YES")
    return {"ok": True}


@app.get("/api/approvals")
def get_approvals():
    with transaction() as db:
        return [dict(row) for row in db.execute("SELECT * FROM approvals ORDER BY id DESC")]


@app.post("/api/approvals/{approval_id}/approve")
def approve_approval(approval_id: int):
    with transaction() as db:
        approval = db.execute(
            "SELECT * FROM approvals WHERE id=?", (approval_id,)
        ).fetchone()
        if not approval:
            raise HTTPException(404, "طلب الموافقة غير موجود")
        db.execute(
            "UPDATE approvals SET status='APPROVED',reviewed_by='owner',executed_at=? WHERE id=?",
            (datetime.now().isoformat(), approval_id),
        )
        if approval["entity_type"] == "decision":
            db.execute(
                "UPDATE decisions SET approval_status='APPROVED' WHERE id=?",
                (approval["entity_id"],),
            )
        audit(db, "owner", "APPROVAL_APPROVED", f"id={approval_id}", approval_required="YES")
    return {"ok": True}


@app.post("/api/approvals/{approval_id}/reject")
def reject_approval(approval_id: int, reason: str = ""):
    with transaction() as db:
        approval = db.execute(
            "SELECT * FROM approvals WHERE id=?", (approval_id,)
        ).fetchone()
        if not approval:
            raise HTTPException(404, "طلب الموافقة غير موجود")
        db.execute(
            "UPDATE approvals SET status='REJECTED',reviewed_by='owner',reason=? WHERE id=?",
            (reason, approval_id),
        )
        if approval["entity_type"] == "decision":
            db.execute(
                "UPDATE decisions SET approval_status='REJECTED' WHERE id=?",
                (approval["entity_id"],),
            )
        audit(db, "owner", "APPROVAL_REJECTED", f"id={approval_id}", approval_required="YES")
    return {"ok": True}


@app.post("/api/protected-actions/execute")
def execute_protected(entity_type: str, entity_id: int, action: str):
    with transaction() as db:
        approval = db.execute(
            "SELECT status FROM approvals WHERE entity_type=? AND entity_id=? "
            "ORDER BY id DESC LIMIT 1",
            (entity_type, entity_id),
        ).fetchone()
        if not approval or approval["status"] != "APPROVED":
            raise HTTPException(403, "مطلوب موافقة المالك")
        audit(db, "owner", "PROTECTED_ACTION_EXECUTED", f"type={entity_type} id={entity_id} action={action}", approval_required="YES")
    return {"ok": True, "executed": False, "reason": "Execution adapter not configured"}


@app.get("/api/products")
def get_products():
    with transaction() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM products WHERE deleted_at IS NULL ORDER BY id DESC"
        )]


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    description: str = ""


@app.post("/api/products")
def create_product(data: ProductCreate):
    with transaction() as db:
        cur = db.execute(
            "INSERT INTO products(name,description) VALUES(?,?)",
            (data.name, data.description),
        )
        audit(db, "owner", "PRODUCT_CREATED", f"id={cur.lastrowid} name={data.name}")
    return {"ok": True, "id": cur.lastrowid}


@app.post("/api/finance/transactions")
def create_finance_transaction(data: FinanceCreate):
    if data.kind not in ("REVENUE", "EXPENSE", "ASSET", "LIABILITY"):
        raise HTTPException(400, "نوع المعاملة غير صالح")
    if data.real_or_estimate not in ("REAL", "ESTIMATE"):
        raise HTTPException(400, "يجب تحديد REAL أو ESTIMATE")
    with transaction() as db:
        cur = db.execute(
            """INSERT INTO finance_transactions
               (kind,amount,currency,recorded_at,description,real_or_estimate)
               VALUES(?,?,?,?,?,?)""",
            (data.kind, data.amount, data.currency, data.recorded_at,
             data.description, data.real_or_estimate),
        )
        audit(db, "owner", "FINANCE_TRANSACTION_RECORDED",
              f"id={cur.lastrowid} kind={data.kind} amount={data.amount}", approval_required="YES")
    return {"ok": True, "id": cur.lastrowid}


@app.get("/api/finance/summary")
def finance_summary():
    with transaction() as db:
        real = db.execute(
            "SELECT kind,SUM(amount) total FROM finance_transactions "
            "WHERE real_or_estimate='REAL' GROUP BY kind"
        ).fetchall()
        estimated = db.execute(
            "SELECT kind,SUM(amount) total FROM finance_transactions "
            "WHERE real_or_estimate='ESTIMATE' GROUP BY kind"
        ).fetchall()
        revenue = sum(r["total"] for r in real if r["kind"] == "REVENUE")
        expense = sum(r["total"] for r in real if r["kind"] == "EXPENSE")
        assets = sum(r["total"] for r in real if r["kind"] == "ASSET")
        liabilities = sum(r["total"] for r in real if r["kind"] == "LIABILITY")
        return {
            "verified": {
                "revenue": revenue,
                "expenses": expense,
                "profit_loss": revenue - expense,
                "cash": assets - liabilities,
                "assets": assets,
                "liabilities": liabilities,
            },
            "estimates": {r["kind"]: r["total"] for r in estimated},
            "note": "Verified totals use only REAL transactions. ESTIMATE values are excluded.",
        }


@app.post("/api/messages")
def send_message(data: MessageCreate):
    department = normalize_department(data.department)
    if not department:
        raise HTTPException(400, "قسم غير صالح")
    with transaction() as db:
        cur = db.execute(
            "INSERT INTO internal_messages(sender_department,recipient_department,message) "
            "VALUES(?,?,?)",
            ("OWNER", department, data.message),
        )
        audit(db, "owner", "INTERNAL_MESSAGE_SENT",
              f"id={cur.lastrowid} recipient={department}")
    return {"ok": True, "id": cur.lastrowid}


@app.get("/api/messages")
def get_messages():
    with transaction() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM internal_messages ORDER BY id DESC LIMIT 200"
        )]


@app.post("/api/rd/research")
def research(query: str):
    query = query.strip()
    if not query:
        raise HTTPException(400, "استعلام البحث مطلوب")
    with transaction() as db:
        existing = db.execute(
            "SELECT value FROM company_memory WHERE department='R&D' AND key=?",
            (query,),
        ).fetchone()
        if existing:
            return {"ok": True, "cached": True, "message": "R&D memory contains this research",
                    "value": existing["value"]}
    search = SearchProvider()
    if not search.status():
        return {"ok": False, "status": "R&D RESEARCH DISABLED",
                "message": "TAVILY_API_KEY or BRAVE_API_KEY is required"}
    results = search.search(query)
    if results is None:
        return {"ok": False, "status": "R&D RESEARCH DISABLED"}
    with transaction() as db:
        for item in results:
            db.execute(
                "INSERT INTO research_sources(objective,title,url,excerpt,provider,retrieved_at) "
                "VALUES(?,?,?,?,?,?)",
                (query, item.get("title"), item.get("url"), item.get("content"),
                 search.status(), datetime.now().isoformat()),
            )
        db.execute(
            "INSERT INTO company_memory(department,key,value,source) VALUES(?,?,?,?)",
            ("R&D", query, str(results), "search provider"),
        )
        audit(db, "R&D", "R&D_RESEARCH_COMPLETED",
              f"query={query} sources={len(results)}")
    return {"ok": True, "cached": False, "results": results}


@app.get("/api/business-opportunities")
def list_business_opportunities():
    """List discovered opportunities. All new discoveries remain unverified."""
    with transaction() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM business_opportunities ORDER BY id DESC LIMIT 500"
        )]


@app.post("/api/business-opportunities/hunt")
def hunt_business_opportunities(data: OpportunityHuntRequest):
    """Search for candidate opportunities; never assert they are open or eligible."""
    query = data.query.strip()
    if len(query) < 3:
        raise HTTPException(400, "عبارة البحث قصيرة جداً")
    search = SearchProvider()
    try:
        if not search.status():
            raise HTTPException(503, "البحث غير مفعّل: يلزم إعداد TAVILY_API_KEY أو BRAVE_API_KEY")
        try:
            results = search.search(query, limit=data.limit)
        except Exception as exc:
            raise HTTPException(502, f"تعذر تنفيذ البحث الخارجي ({type(exc).__name__})") from exc
        if results is None:
            raise HTTPException(503, "مزود البحث غير متاح")

        now = datetime.now().isoformat(timespec="seconds")
        saved = []
        with transaction() as db:
            for item in results:
                url = (item.get("url") or "").strip()
                parsed = urlparse(url)
                if parsed.scheme not in ("http", "https") or not parsed.netloc:
                    continue
                title = (item.get("title") or "Untitled opportunity").strip()[:500]
                summary = (item.get("content") or "").strip()[:10000]
                db.execute(
                    """INSERT OR IGNORE INTO business_opportunities
                       (title,source_url,summary,search_query,provider,status,retrieved_at)
                       VALUES(?,?,?,?,?,'UNVERIFIED',?)""",
                    (title, url, summary, query, item.get("provider") or search.status(), now),
                )
                row = db.execute(
                    "SELECT * FROM business_opportunities WHERE source_url=?", (url,)
                ).fetchone()
                if row:
                    saved.append(dict(row))
            audit(db, "R&D", "BUSINESS_OPPORTUNITIES_HUNTED",
                  f"query={query[:200]} candidates={len(saved)}",
                  "Search results are candidates only; open status, eligibility and deadlines require manual verification")
        return {
            "ok": True,
            "query": query,
            "count": len(saved),
            "status": "UNVERIFIED",
            "message": "هذه نتائج أولية؛ يجب التحقق من الجهة المصدرة وآخر أجل والأهلية من المصدر الأصلي.",
            "results": saved,
        }
    finally:
        search.close()


@app.get("/api/opportunities")
def get_opportunities():
    with transaction() as db:
        exists = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='market_opportunities'"
        ).fetchone()
        if not exists:
            return []
        return [dict(row) for row in db.execute(
            "SELECT * FROM market_opportunities ORDER BY id DESC"
        )]


@app.get("/api/goals")
def get_goals():
    with transaction() as db:
        return [dict(row) for row in db.execute(
            "SELECT * FROM company_goals WHERE deleted_at IS NULL ORDER BY id DESC"
        )]


class GoalCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)


@app.post("/api/goals")
def create_goal(data: GoalCreate):
    with transaction() as db:
        cur = db.execute(
            "INSERT INTO company_goals(title,status,created_at) VALUES(?,?,?)",
            (data.title.strip(), "ACTIVE", datetime.now().isoformat()),
        )
        audit(db, "owner", "GOAL_CREATED", f"id={cur.lastrowid} title={data.title}")
    return {"ok": True, "id": cur.lastrowid}


@app.post("/api/departments/{department}/run")
def run_department(department: str, objective: str):
    department = normalize_department(department)
    if not department:
        raise HTTPException(404, "القسم غير موجود")
    if not provider.status().get("connected", False):
        raise HTTPException(503, "AI NOT CONNECTED")
    role = {
        "R&D": "Research and verify evidence; never invent facts.",
        "CTO": "Produce code/test recommendations and identify technical risks.",
        "CMO": "Create a plan grounded only in supplied evidence.",
        "SALES": "Create an acquisition strategy grounded only in supplied evidence.",
        "CFO": "Use only recorded transaction data; label estimates.",
        "CEO": "Review objectives and coordinate departments.",
    }[department]
    prompt = f"Department: {department}\nObjective: {objective}\nReturn findings, analysis, recommendations, risks, and next actions."
    text = provider.generate(prompt, role)
    with transaction() as db:
        cur = db.execute(
            """INSERT INTO reports(department,title,content,report_type,objective,
               findings,analysis,recommendations,risks,next_actions,fact_assumption_estimate)
               VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (department, f"{department} objective report", text, "ESTIMATE",
             objective, "", text, "", "", "", "facts must be externally verified"),
        )
        audit(db, department, "AI_REPORT_CREATED", f"id={cur.lastrowid}",
              "AI-generated report; external facts and sources have not been independently verified")
    return {"ok": True, "report_id": cur.lastrowid}


@app.post("/api/ceo/run-cycle")
def ceo_run_cycle():
    with transaction() as db:
        goals = [dict(row) for row in db.execute(
            "SELECT * FROM company_goals WHERE status='ACTIVE' LIMIT 50"
        )]
        missing = []
        for goal in goals:
            existing = db.execute(
                "SELECT 1 FROM tasks WHERE objective_id=? LIMIT 1",
                (goal["id"],),
            ).fetchone()
            if not existing:
                cur = db.execute(
                    """INSERT INTO tasks(department,title,status,created_at,objective_id,priority)
                       VALUES('CEO',?,?,?, ?,3)""",
                    (goal["title"], "CREATED", datetime.now().isoformat(), goal["id"]),
                )
                missing.append(cur.lastrowid)
        audit(db, "CEO", "CEO_CYCLE_COMPLETED",
              f"active_goals={len(goals)} tasks_created={len(missing)}")
    return {"ok": True, "tasks_created": missing}


def _ceo_loop():
    interval = int(os.environ.get("NEXAWORKS_CEO_LOOP_INTERVAL", "60"))
    while True:
        try:
            ceo_run_cycle()
        except Exception:
            pass
        time.sleep(max(interval, 5))


if os.environ.get("NEXAWORKS_CEO_LOOP", "1") == "1":
    threading.Thread(target=_ceo_loop, daemon=True).start()


PAGE = r"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NexaWorks AI</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101827;color:#eaf1f8;font-family:Arial}
header{background:#17243a;padding:16px 24px;border-bottom:1px solid #34445b}
nav{display:flex;gap:6px;flex-wrap:wrap;padding:10px 24px;background:#111a29}
nav button{background:#243650;color:#fff;border:0;border-radius:7px;padding:9px;cursor:pointer}
main{max-width:1200px;margin:auto;padding:18px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}
.card{background:#1b2a40;border:1px solid #34445b;border-radius:10px;padding:14px;margin:8px 0}
input,textarea,select,button.api{padding:10px;border-radius:7px;border:0;margin:4px}
input,textarea,select{max-width:100%}.banner{background:#7a4b12;color:#fff;padding:8px;border-radius:7px}
.ok{color:#66d9a2}.muted{color:#aab8ca}
</style></head><body>
<header><h1>NexaWorks AI</h1><div id="banner"></div></header>
<nav id="nav">
<button onclick="page='overview';load()">Executive Overview</button>
<button onclick="page='departments';load()">Departments</button>
<button onclick="page='employees';load()">AI Employees</button>
<button onclick="page='tasks';load()">Tasks</button>
<button onclick="page='reports';load()">Reports</button>
<button onclick="page='decisions';load()">Decisions</button>
<button onclick="page='approvals';load()">Approvals</button>
<button onclick="page='products';load()">Products</button>
<button onclick="page='opportunities';load()">Market Opportunities</button>
<button onclick="page='finance';load()">Finance</button>
<button onclick="page='messages';load()">Internal Communications</button>
<button onclick="page='settings';load()">System Settings</button>
</nav>
<main><div id="content">جاري التحميل...</div></main>
<script>
let page='overview';
async function api(url,opt={}){const r=await fetch(url,opt);const d=await r.json();if(!r.ok)throw Error(d.detail||'خطأ');return d}
async function load(){
 try{
  const ai=await api('/api/ai/status');
  document.getElementById('banner').innerHTML=ai.status=== 'AI NOT CONNECTED'
   ? '<span class="banner">AI NOT CONNECTED</span>' : '<span class="ok">'+ai.status+' connected</span>';
  if(page==='overview'){
   const d=await api('/api/dashboard');
   document.getElementById('content').innerHTML='<h2>Executive Overview</h2><div class="grid">'+
    Object.entries(d.counts).map(([k,v])=>'<div class="card"><b>'+k+'</b><h2>'+v+'</h2></div>').join('')+
    '</div><p>Pending approvals: '+d.pending_approvals+'</p>'+
    '<p class="muted">Present legacy DEMO reports: '+d.demo_reports_present+'</p>';
  }else if(page==='departments'){
   const d=await api('/api/departments');
   document.getElementById('content').innerHTML='<h2>Departments</h2><div class="grid">'+d.map(x=>'<div class="card"><b>'+x.name+'</b><p>'+x.status+'</p></div>').join('')+'</div>';
  }else if(page==='employees'){
   const d=await api('/api/employees');
   document.getElementById('content').innerHTML='<h2>AI Employees</h2>'+d.map(x=>'<div class="card"><b>'+x.name+'</b><p>'+x.department+' — '+x.status+'</p></div>').join('');
  }else if(page==='tasks'){
   const d=await api('/api/tasks');
   document.getElementById('content').innerHTML='<h2>Tasks</h2><div class="card"><input id="taskDep" value="CEO"><input id="taskTitle" placeholder="عنوان المهمة"><button class="api" onclick="createTask()">إضافة مهمة</button></div>'+d.map(x=>'<div class="card"><b>'+x.title+'</b><p>'+x.department+' — '+x.status+'</p></div>').join('');
  }else if(page==='reports'){
   const d=await api('/api/reports');
   document.getElementById('content').innerHTML='<h2>Reports</h2>'+d.map(x=>'<div class="card"><b>'+x.title+'</b><p>'+x.department+' — '+x.report_type+'</p><p>'+ (x.analysis||x.content||'')+'</p></div>').join('');
  }else if(page==='decisions'){
   const d=await api('/api/decisions');
   document.getElementById('content').innerHTML='<h2>Decisions</h2>'+d.map(x=>'<div class="card"><b>'+x.title+'</b><p>'+x.approval_status+'</p></div>').join('');
  }else if(page==='approvals'){
   const d=await api('/api/approvals');
   document.getElementById('content').innerHTML='<h2>Approvals</h2>'+d.map(x=>'<div class="card"><b>'+x.entity_type+' #'+x.entity_id+'</b><p>'+x.status+'</p><button class="api" onclick="approveApproval('+x.id+')">Approve</button> <button class="api" onclick="rejectApproval('+x.id+')">Reject</button></div>').join('');
  }else if(page==='products'){
   const d=await api('/api/products');
   document.getElementById('content').innerHTML='<h2>Products</h2>'+d.map(x=>'<div class="card"><b>'+x.name+'</b><p>'+x.description+'</p></div>').join('');
  }else if(page==='opportunities'){
   const d=await api('/api/opportunities');
   document.getElementById('content').innerHTML='<h2>Market Opportunities</h2>'+d.map(x=>'<div class="card"><b>'+x.title+'</b><p>'+x.description+'</p></div>').join('');
  }else if(page==='finance'){
   const d=await api('/api/finance/summary');
   document.getElementById('content').innerHTML='<h2>Finance</h2><pre>'+JSON.stringify(d,null,2)+'</pre>';
  }else if(page==='messages'){
   const d=await api('/api/messages');
   document.getElementById('content').innerHTML='<h2>Internal Communications</h2>'+d.map(x=>'<div class="card"><b>'+x.sender_department+' → '+x.recipient_department+'</b><p>'+x.message+'</p></div>').join('');
  }else{
   document.getElementById('content').innerHTML='<h2>System Settings</h2><p class="muted">AI and search providers are configured only through environment variables.</p><button class="api" onclick="api(&quot;/api/ceo/run-cycle&quot;).then(load)">Run CEO cycle</button>';
  }
 }catch(e){document.getElementById('content').innerText=e.message}
}
async function createTask(){
 await api('/api/tasks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({department:document.getElementById('taskDep').value,title:document.getElementById('taskTitle').value})});
 load();
}
async function approveApproval(id){await api('/api/approvals/'+id+'/approve',{method:'POST'});load();}
async function rejectApproval(id){await api('/api/approvals/'+id+'/reject',{method:'POST'});load();}
load();
</script></body></html>"""


@app.get("/", include_in_schema=False)
def home():
    from pathlib import Path
    from fastapi.responses import FileResponse
    return FileResponse(Path(__file__).resolve().parent / "static" / "company_3d.html")


# NexaWorks Phase 9: 3D Virtual Company
from fastapi.responses import FileResponse as _NexaFileResponse
from pathlib import Path as _NexaPath


@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
def dashboard_page():
    return HTMLResponse(PAGE)

@app.get("/company-3d", include_in_schema=False)
def nexaworks_3d_company():
    return _NexaFileResponse(_NexaPath(__file__).parent / "static" / "company_3d.html")
