"""Safe single-task worker for NexaWorks.

A completed task means generation finished; its report remains ESTIMATE until
claims are supported by independently retrieved evidence.
"""
import json
import time
import uuid
from datetime import datetime, timedelta

from ai_provider import AIProvider
from database import audit, connect

LOCK_OWNER = f"worker-{uuid.uuid4()}"
LOCK_TIMEOUT_MINUTES = 30
provider = AIProvider()


def _as_report(text):
    """Parse JSON reports when possible; preserve plain text without inventing fields."""
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:].strip()
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except (json.JSONDecodeError, TypeError):
        pass
    return {"objective": "", "research": "Not performed by this worker",
            "findings": "", "analysis": raw, "alternatives": "",
            "recommendations": "", "risks": "", "results": "",
            "next_actions": "", "fact_assumption_estimate":
            "AI-generated analysis; facts and sources have not been independently verified"}


def work_once(ai_provider=None):
    ai = ai_provider or provider
    db = connect()
    task_id = None
    try:
        db.execute("PRAGMA busy_timeout=30000")
        # BEGIN IMMEDIATE serializes claims so two workers cannot claim one task.
        db.execute("BEGIN IMMEDIATE")
        stale_before = (datetime.now() - timedelta(minutes=LOCK_TIMEOUT_MINUTES)).isoformat()
        db.execute("UPDATE tasks SET status='FAILED', lock_owner=NULL, locked_at=NULL "
                   "WHERE status IN ('ASSIGNED','ANALYZING','REVIEWING') "
                   "AND locked_at IS NOT NULL AND locked_at < ?", (stale_before,))
        task = db.execute("""SELECT * FROM tasks
            WHERE status IN ('CREATED','ASSIGNED','FAILED') AND retries < max_retries
              AND (lock_owner IS NULL OR locked_at IS NULL)
            ORDER BY priority ASC, id ASC LIMIT 1""").fetchone()
        if not task:
            db.commit()
            return False
        task_id = task["id"]
        blocked = db.execute("""SELECT COUNT(*) FROM task_dependencies td
            JOIN tasks t ON t.id=td.depends_on_task_id
            WHERE td.task_id=? AND t.status!='COMPLETED'""", (task_id,)).fetchone()[0]
        if blocked:
            db.commit()
            return False
        status = ai.status()
        if not status or not status.get("connected"):
            db.rollback()
            return False
        now = datetime.now().isoformat(timespec="seconds")
        claimed = db.execute("""UPDATE tasks SET status='ASSIGNED', lock_owner=?, locked_at=?,
            retries=retries+1 WHERE id=? AND (lock_owner IS NULL OR locked_at IS NULL)""",
            (LOCK_OWNER, now, task_id)).rowcount
        if not claimed:
            db.rollback()
            return False
        db.execute("UPDATE tasks SET status='ANALYZING' WHERE id=? AND lock_owner=?", (task_id, LOCK_OWNER))
        db.commit()

        prompt = (f"Department: {task['department']}\nTask: {task['title']}\n"
                  "Produce a structured report. State clearly when research or verification was not performed.")
        output = ai.generate(prompt, f"NexaWorks {task['department']} department employee")
        report = _as_report(output)
        # Without stored source records and verification, never label AI text as REAL.
        with db:
            db.execute("UPDATE tasks SET status='REVIEWING' WHERE id=? AND lock_owner=?", (task_id, LOCK_OWNER))
            cur = db.execute("""INSERT INTO reports(department,title,content,report_type,objective,
                research_performed,sources,findings,analysis,recommendations,risks,results,
                next_actions,fact_assumption_estimate)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (task["department"], f"Task {task_id} report", output, "ESTIMATE",
                 str(report.get("objective", task["title"])), str(report.get("research", "Not independently verified")),
                 "", str(report.get("findings", "")), str(report.get("analysis", "")),
                 str(report.get("recommendations", "")), str(report.get("risks", "")),
                 str(report.get("results", "")), str(report.get("next_actions", "")),
                 str(report.get("fact_assumption_estimate", "AI-generated; independently unverified"))))
            db.execute("UPDATE tasks SET status='COMPLETED',result=?,lock_owner=NULL,locked_at=NULL WHERE id=? AND lock_owner=?",
                       (output, task_id, LOCK_OWNER))
            audit(db, LOCK_OWNER, "TASK_COMPLETED", f"id={task_id} report_id={cur.lastrowid}",
                  "AI generation completed; report is marked ESTIMATE pending verification")
        return True
    except Exception as exc:
        db.rollback()
        if task_id is not None:
            with db:
                db.execute("UPDATE tasks SET status='FAILED',lock_owner=NULL,locked_at=NULL WHERE id=? AND lock_owner=?",
                           (task_id, LOCK_OWNER))
                audit(db, LOCK_OWNER, "TASK_FAILED", f"id={task_id} error_type={type(exc).__name__}")
        return False
    finally:
        db.close()


def run():
    while True:
        work_once()
        time.sleep(5)


if __name__ == "__main__":
    run()
