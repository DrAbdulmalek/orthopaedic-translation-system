# مخطط قاعدة البيانات — SCHEMA

المصدر الرسمي: `src/ortho_kts/storage/schema.sql`. كل الجداول مع `IF NOT EXISTS`
وقيود CHECK صارمة على الحالات والأنواع.

## المعرّفات (ID Schemes)

| المعرّف | النمط | مثال |
|---|---|---|
| `sentence_id` | `{BOOK}_{LANG}_P{####}_S{####}` | `CAMPBELL_EN_P112_S05` / `CAMPBELL_AR_P112_S05` |
| `alignment_id` | عداد رقمي يُعرض `A-{n}` | `A-000042` |
| `concept_id` | `C-{######}` | `C-000123` |
| تتبع خارجي | URN مسطّح في `external_json` | `{"snomed":"…","ao_ota":"31-B3"}` |

## الجداول

### books / documents
مرجع الكتب (كود، عنوان، طبعة، سنة، ISBN، ترخيص) ومستنداتها بدور
`source` (EN) أو `target` (AR).

### segments
كل جملة بسطر واحد: النص الخام + `text_norm` (مطبَّع عربي/مُرمَّز إنجليزي)،
`page`، `bbox_json` (من PDF)، `section_path`، و`kind` ∈
`body | caption | table_cell | footnote` — الجداول والتعليقات لا تُحاذى كجمل
بل كوحدات مستقلة.

### alignments
أزواج معرّفات الجمل (JSON) مع `align_type` ∈ `1:1 | 1:2 | 1:3 | 2:1 | 3:1 |
UNALIGNED_SRC | UNALIGNED_TGT`، `confidence`، `breakdown_json` (تفكيك درجة
الثقة)، و`status` إلزامي.

### concepts + terms
الطبقة المفهومية: مفهوم واحد → تسميات بلغتين مع
`term_type` ∈ `fullForm | shortForm | abbreviation | variant`،
`is_preferred` (اقتراح المحرك فقط)، و`UNIQUE(concept_id, lang, term_norm)`.

### corrections
دورة التصحيح المستمرة: كل تعديل بشري (حتى انتقال الحالة) يُسجَّل
قبل/بعد/مراجع ليُعاد تطبيقه آلياً على الملفات المستقبلية.

### qa_flags
أعلام المحرك: `LOW_CONFIDENCE`, `SUSPECTED_OMISSION`, `SUSPECTED_ADDITION`,
`TERM_CONFLICT`, `BIDIRECTIONAL_MISMATCH` مع `resolved` للإغلاق اليدوي.

## الاستعلامات الشائعة

```sql
-- كل ما يحتاج مراجعة بشري أولاً (الأضعف أولاً)
SELECT a.alignment_id, a.align_type, a.confidence
FROM alignments a WHERE a.status = 'UNPROVEN'
ORDER BY a.confidence ASC LIMIT 50;

-- المفاهيم المتعارضة (مترادفات عربية متعددة بلا غلبة)
SELECT c.concept_id, COUNT(DISTINCT t.term_norm) v
FROM concepts c JOIN terms t ON t.concept_id=c.concept_id AND t.lang='ar'
GROUP BY c.concept_id HAVING v >= 3;
```
