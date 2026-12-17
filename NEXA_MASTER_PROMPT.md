# NEXAWORKS AI: MASTER AUTONOMOUS BUILD

## RULES (never break)
1. Work ONLY inside the existing nexaworks-ai repo. Never create a new project.
2. Never delete existing files, DB records, tables, reports, tasks, backups.
3. Before ANY change: create a timestamped backup folder (code + SQLite DB) in ./backups/.
4. Never use mock/fake data. Never fake AI output. API keys ONLY from environment variables.
   If no valid key exists, show "AI NOT CONNECTED" and produce no fake research or reports.
5. Never invent market data, customers, sales, revenue, expenses. Separate: verified facts / assumptions / estimates.
6. Stack: Python + SQLite + FastAPI, lightweight Arabic RTL HTML/CSS/JS dashboard, low-resource friendly.
7. Never claim a phase is done unless its tests pass. Run the tests and show real results.
8. If a phase fails after 3 fix attempts: STOP, write the failure to PROGRESS.md, and do not continue.

## PROGRESS TRACKING (resume support)
- Keep ./PROGRESS.md. At start, read it. Skip phases already marked DONE.
- After each phase, append: phase name, files changed, tests run + results, status DONE/FAILED, date.
- After each phase, print a 5-line report, then continue to the next phase automatically ONLY if status is DONE.

## PHASE 0: INSPECT + BACKUP
- Read PLAN.md and all existing code, DB schema, running services.
- Write a short summary of the current architecture into PROGRESS.md.
- Create backup. Set up tests folder (pytest) if missing.

## PHASE 1: DATABASE + AUDIT
- Safe migration (backup first, transactions, no data loss).
- Tables: departments, employees, tasks, task_dependencies, decisions, reports, research_sources, products, finance_transactions (real vs estimate flag), company_memory, internal_messages, audit_log, approvals.
- audit_log records: who, what changed, when, why, approval required (yes/no).
- Input validation on all write endpoints. Tests for migration and audit.

## PHASE 2: AI PROVIDER ABSTRACTION
- Modular provider interface: OpenAI, Claude, Gemini (env vars: OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY). Easy to add more.
- /api/ai/status returns connected provider or "AI NOT CONNECTED".
- Optional search provider via env var (TAVILY_API_KEY or BRAVE_API_KEY). If missing, R&D research is disabled with a clear message, never faked.
- Tests: with no key -> NOT CONNECTED; with mocked HTTP layer only inside tests -> correct parsing.

## PHASE 3: TASK ENGINE
- Statuses: CREATED -> ASSIGNED -> RESEARCHING -> ANALYZING -> EXECUTING -> REVIEWING -> COMPLETED or FAILED.
- Support dependencies, priority, deadline, retries (max 3), duplicate-execution prevention (lock), DB transactions.
- Background worker runs tasks; each employee has role prompt + persistent memory.
- Tests: state transitions, dependency blocking, retry, no double execution.

## PHASE 4: REPORTS + DECISIONS + APPROVALS
- Report fields: objective, research performed, sources, findings, analysis, recommendations, risks, results, next actions, fact/assumption/estimate labels.
- Decision fields: title, department, evidence, analysis, alternatives, benefits, risks, estimated cost, confidence, recommended action, approval status, execution result.
- CEO evaluates department recommendations. Owner approval REQUIRED for financial, external, or irreversible actions. Protected actions never run without approved authorization.
- Tests: protected action blocked without approval, allowed after approval.

## PHASE 5: DEPARTMENT LOGIC (6 departments: CEO, R&D, CTO, CMO, SALES, CFO)
- R&D: real web research via search provider, store sources + history, no repeat of completed research (check company_memory first).
- CMO: plan based on R&D output. SALES: acquisition strategy. CTO: code + tests. 
- CFO: compute ONLY from recorded transactions (revenue, expenses, P&L, cash, budgets, forecasts labeled as estimates).
- Owner can add/edit/disable/remove departments and employees safely (soft delete).
- Tests per department with provider mocked only in tests.

## PHASE 6: CEO ORCHESTRATION ENGINE
- Persistent background loop: review objectives, find missing work, create tasks, assign, monitor, evaluate results, request revisions, produce executive report.
- Employees coordinate via structured tasks + shared company memory (previous research, decisions, tasks, objectives, products, reports, lessons).
- Start/stop control per employee. Logging + error handling. Tests for loop.

## PHASE 7: DASHBOARD (Arabic RTL, lightweight)
Pages: Executive Overview, Departments, AI Employees, Tasks, Reports, Decisions, Approvals, Products, Market Opportunities, Finance, Internal Communications, System Settings.
- Show live status, task progress, employee activity. Show "AI NOT CONNECTED" banner when no key.
- Owner actions: create goals, assign tasks, review reports, approve/reject decisions, start/stop employees, manage departments/products, view finance.
- Connect every page to the real API. No static demo data.

## PHASE 8: FINAL VERIFICATION
- Run full test suite. Start the server. Hit every critical endpoint. Verify: backup exists, audit log works, approvals block protected actions, no fake data anywhere.
- Write final report in PROGRESS.md with honest results: what works, what is partial, what needs API keys.

START NOW with Phase 0. Do not ask questions unless blocked.
