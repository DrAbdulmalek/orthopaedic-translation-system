# سير العمل — WORKFLOW

## دورة الحياة

```
استخراج → محاذاة → مصطلحات (UNPROVEN)
   │
   ├─ تقرير QA + XLIFF للمراجع (الطبيب)
   │       ├─ اعتماد   → PROVEN  (يدخل السجل المحمي)
   │       ├─ تعارض    → BLOCKED (يُحسم يدوياً)
   │       └─ تصحيح    → يُدوَّن في corrections ويُطبَّق آلياً لاحقاً
   └─ تصدير TMX/TBX فقط لما تجاوز min_confidence وما أُقرّ
```

### القواعد الثابتة

1. **لا اعتماد آلي للمحاذاة منخفضة الثقة** (أقل من 0.45 افتراضياً) — تُرفع
   كأعلام `LOW_CONFIDENCE`.
2. **لا استبدال آلي لمصطلح** لمجرد تطابق نصي: السياق والتخصص والتركيب النحوي
   أولوية. المحرك يقترح فقط (`is_preferred` اقتراح).
3. **المفاهيم BLOCKED لا تُصدَّر** إلى TMX النهائي حتى تُحسم.
4. **الترجمة العربية في الكتاب المترجم مصدر لغوي** (تغذية الذاكرة والمسرد)،
   أما «مصدر الحقيقة الطبية» للامتحان فهي النص الإنجليزي الحديث.

## جولة المراجعة العملية (CLI)

```bash
# 1) شغّل العرض وافتح التقرير
ortho-kts pilot --src ch04_en.txt --tgt ch04_ar.txt --out out/ch04
xdg-open out/ch04/pilot_report.html

# 2) اعتمد محاذاة اختبرتها في التقرير
ortho-kts set-status --db out/ch04/pilot.sqlite3 --entity alignment --id 3 --status proven --reviewer DR_A

# 3) احسم مفهوماً متعارضاً (BLOCKED) بعد توحيد الترجمة
ortho-kts set-status --db out/ch04/pilot.sqlite3 --entity concept --id C-000006 --status proven

# 4) صدّر ما أُقر فقط
ortho-kts export --db out/ch04/pilot.sqlite3 --format tmx,tbx --out out/ch04/exports --min-confidence 0.75
```

## التكامل مع أدوات CAT (XLIFF ذهاباً وإياباً)

1. `ortho-kts export --format xliff` → افتح الملف في memoQ/Trados/OmegaT.
2. عدّل الأهداف المنخفضة الثقة وأغلق المقاطع.
3. أعد استيراد الملف المصحح (قادم في الإصدار القادم: `xliff import`) لترتفع
   المحاذات المصححة إلى PROVEN وتُدوَّن الفروق في `corrections`.

## قياس الجودة (Gold Standard)

انظر `docs/GOLD_STANDARD.md` — لا توسّع النطاق قبل أن يحقق المحرك على فصلك
التجريبي دقة معيارية (هدف أولي: F1 ≥ 0.85 على 1:1، ومعدل UNALIGNED حقيقي
مقبول ≤ 10%).
