NexaWorks AI — تحديث 2: Business Opportunities Hunter
التاريخ: 2026-12-13

ما الذي يضيفه هذا التحديث؟
- جدول مستقل لحفظ الفرص المكتشفة، مع رابط المصدر ومقتطف البحث ومزوده ووقت الاسترجاع.
- POST /api/business-opportunities/hunt لتنفيذ بحث خارجي عبر Tavily أو Brave Search.
- GET /api/business-opportunities لعرض النتائج المحفوظة.
- منع الروابط غير HTTP/HTTPS، ومنع تكرار الفرصة بحسب رابط المصدر.
- كل نتيجة جديدة تُسجّل UNVERIFIED؛ لا نزعم أنها مفتوحة أو مناسبة أو أن الموعد النهائي صحيح.
- لا يوجد تقديم تلقائي أو تواصل خارجي أو التزام مالي.

التثبيت داخل Codespaces:
1) ارفع ملف ZIP إلى جذر /workspaces/nexaworks-aii.
2) افتح Terminal من جذر المشروع.
3) نفّذ: unzip -o NexaWorks_Hunter_Update_20261213.zip -d .nexa_hunter_update
4) ثم: bash .nexa_hunter_update/apply_update.sh
5) ثم: python -m pytest tests/ -q

السكريبت يحفظ نسخاً من الملفات التي سيستبدلها داخل backups/ قبل التغيير، ولا يلمس company.db أو ملفات الأسرار أو مجلد النسخ الاحتياطية.

لتفعيل البحث الفعلي يلزم إعداد TAVILY_API_KEY أو BRAVE_API_KEY كـ Codespaces Secret.
لا تضع المفتاح في الكود أو في المحادثة. بدون مفتاح البحث، سيُرجع المسار HTTP 503 بأمان.
