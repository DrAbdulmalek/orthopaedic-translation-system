# Orthopaedic Knowledge & Translation System (ortho-kts)

**منظومة المعرفة والترجمة العظمية** — منظومة Local-First لمحاذاة الجمل بين الكتب العظمية الإنجليزية وترجماتها العربية، وبناء مسارد اصطلاحية احترافية قابلة للتتبع، تعمل محلياً بالكامل على Manjaro دون أي اتصال سحابي.

> الهدف ليس مجرد كتاب عظمي ثنائي اللغة، بل بناء **Orthopaedic Translation Memory + Terminology Knowledge Base** تصبح مرجعاً اصطلاحياً متخصصاً لترجمة الكتب والأبحاث والتقارير الطبية.

---

## الفلسفة المعمارية (Local-First)

| المبدأ | التطبيق |
|---|---|
| معالجة محلية 100% | لا تُرفع الكتب أو قواعدك الطبية إلى أي خدمة خارجية |
| تبعيات أساسية صفرية | النواة تعمل بـ Python القياسي فقط؛ النماذج الثقيلة اختيارية |
| تتبّع كامل (Provenance) | كل معلومة ترتبط بالكتاب والطبعة والفصل والصفحة والجملة |
| طبقة مفهومية (Concept-Oriented) | تمييز المفهوم (ISO 704/1087) عن التسمية لمنع تشتت المترادفات |
| سير عمل صارم | كل مصطلح/محاذاة إما `PROVEN` أو `UNPROVEN` أو `BLOCKED` |
| توافق مع أدوات CAT | تصدير TMX 1.4b وTBX-Basic وXLIFF 2.x وCSV/XLSX |

## بنية المنظومة

```mermaid
flowchart TB
    subgraph INPUT["المصادر"]
        B1["كتب إنجليزية (PDF)"]
        B2["ترجمات عربية (PDF/DOCX/TXT)"]
        R1["TMX / مسارد / قواعد مصطلحات"]
    end
    subgraph PIPE["خط الإنتاج المحلي"]
        E1["extraction<br/>PyMuPDF + bbox"]
        S1["segmentation<br/>SRX-inspired + تطبيع عربي"]
        A1["alignment<br/>1:1 · 1:N · N:1 · Unaligned<br/>+ درجة ثقة مركّبة"]
        T1["terminology<br/>استخراج مصطلحات مركبة + سجلات مفهومية"]
        Q1["qa<br/>تقارير HTML + أعلام تدقيق"]
    end
    subgraph OUT["المخرجات"]
        D1[("SQLite<br/>schema موحّد")]
        O1["TMX / JSONL"]
        O2["TBX / CSV / XLSX"]
        O3["XLIFF للمراجعة"]
        O4["QA Report HTML"]
    end
    B1 --> E1 --> S1 --> A1 --> T1 --> D1
    B2 --> E1
    R1 --> T1
    D1 --> O1 & O2 & O3 & O4
```

## التثبيت السريع

```bash
# النواة (بلا تبعيات خارجية — تعمل فوراً)
pip install -e .

# إضافات اختيارية حسب الحاجة
pip install -e ".[pdf]"       # استخراج من PDF (PyMuPDF)
pip install -e ".[semantic]"  # تضمينات دلالية (LaBSE / BGE-M3)
pip install -e ".[excel]"     # تصدير XLSX (openpyxl)
pip install -e ".[dev]"       # الاختبارات (pytest)
```

## الاستخدام السريع

```bash
# 1) تجربة متكاملة على بيانات نموذجية (فصل تجريبي: كسور عنق الفخذ)
ortho-kts pilot --src data/samples/femoral_head_en.txt \
                --tgt data/samples/femoral_head_ar.txt \
                --out out/pilot

# 2) أو خطوة بخطوة
ortho-kts init-db out/ortho.db
ortho-kts align   --src data/samples/femoral_head_en.txt \
                  --tgt data/samples/femoral_head_ar.txt \
                  --book-code SAMPLE --db out/ortho.db
ortho-kts terms   --db out/ortho.db
ortho-kts export  --format tmx --db out/ortho.db --out out/exports
ortho-kts export  --format csv --db out/ortho.db --out out/exports
ortho-kts report  --db out/ortho.db --out out/report.html
ortho-kts stats   --db out/ortho.db

# 3) استخراج نصوص PDF مع إحداثيات الجمل (يتطلب الحزمة [pdf])
ortho-kts extract-pdf --pdf book.pdf --out out/blocks.jsonl
```

> بدون الحزمة `[semantic]` يعمل محرك المحاذاة بمشابه معجمي (تطابق لفظي + trigrams محرفية + مطابقة أرقام) — مناسب للبدء والاختبار. عند تثبيت `sentence-transformers` يستخدم التشابه الدلالي (LaBSE أو BGE-M3) ليلتقط المحاذاة حتى مع إعادة الصياغة أو دمج الجمل.

## أنواع المحاذاة ودرجة الثقة

كل محاذاة تصنَّف إلى أحد الأنواع: **1:1** (جملة ↔ جملة)، **1:N** (جملة ↔ عدة جمل)، **N:1** (عدة جمل ↔ جملة)، **UNALIGNED** (لا مقابل واضح — يُعلَّم كحذف/إضافة مشتبه بها من المترجم).

درجة الثقة مركّبة من: التشابه اللفظي + التشابه الدلالي (عند توفره) + مطابقة الأرقام والوحدات + عقوبة نسبة الأطوال. المحاذاة منخفضة الثقة لا تُعتمد آلياً بل تُرسل للمراجعة البشرية.

## سجل اصطلاحي مفهومي (Concept Record)

```
Concept C-000001  ·  status: UNPROVEN
├── EN preferred: Avascular Necrosis (AVN)      [fullForm]
├── EN synonyms : Osteonecrosis · Femoral Head Necrosis
├── AR preferred: النخر العظمي اللاوعائي
├── AR synonyms : النخر اللاوعائي · التنخر العظمي اللاوعائي
├── subjectField: Hip Surgery · Orthopaedic Pathology
├── alignment   : A-000002  ·  confidence 0.87  ·  SAMPLE_P0001_S0002
└── external    : SNOMED CT · ICD-10 · AO/OTA (تُربط يدوياً)
```

## دورة حياة الحالة (PROVEN / UNPROVEN / BLOCKED)

- **UNPROVEN**: استخرجه المحرك آلياً ولم يُراجع بعد.
- **PROVEN**: راجعه الطبيب واعتمده — يدخل السجل المحمي ولا يتجاوزه النظام.
- **BLOCKED**: تعارض مع المسرد المحمي أو بين طبعات — يتطلب قراراً يدوياً.

كل تصحيح بشري يُحفظ في جدول `corrections` ليُطبَّق آلياً على الملفات المستقبلية.

## خطة المشروع التجريبي (Pilot)

1. اختيار فصل واحد (كسور عنق الفخذ) بنسخته الإنجليزية والعربية من الطبعة نفسها إن أمكن.
2. بناء Gold Standard يدوي لـ 300–500 زوج جملة (قالبه في `data/gold_standard/`).
3. قياس Precision/Recall/F1 للمحاذاة واستخراج المصطلحات على المعيار الذهبي.
4. معايرة عتبات الثقة ثم التوسع إلى بقية الكتب والتخصصات.

انظر `docs/` للتفاصيل: [ARCHITECTURE](docs/ARCHITECTURE.md) · [SCHEMA](docs/SCHEMA.md) · [WORKFLOW](docs/WORKFLOW.md) · [STYLE_GUIDE_AR](docs/STYLE_GUIDE_AR.md) · [GOLD_STANDARD](docs/GOLD_STANDARD.md)

## ملاحظة حقوقية مهمة

يمكن تحليل النسختين التي تملك حق الوصول إليهما للاستخدام الشخصي وفق الترخيص والقانون المنطبق. المخرجات الافتراضية للمنظومة **مسارد اصطلاحية وبيانات تتبع وصياغات تعليمية أصلية** — لا نسخاً موازية للنصوص الكاملة المحمية. الترجمة العربية نفسها عمل محمي وللمترجم حقوق عليها. انظر LICENSE.

## الحالة الحالية

- ✅ النواة: تطبيع عربي، تقطيع جمل بمعايير طبية، محاذاة DP بدرجات ثقة، استخراج مصطلحات مركبة، مخزن مفاهيم، قاعدة SQLite موحدة.
- ✅ التصدير: TMX 1.4b · TBX-Basic · XLIFF 2.0 · CSV (+XLSX اختيارياً) · تقرير QA HTML.
- ✅ الاختبارات: pytest تغطي النواة والتصدير.
- ⏳ الطريق: تكامل XLIFF ذهاباً وإياباً مع أدوات CAT، كشف تعارض المصطلحات بين الطبعات، تتبع تطور المصطلحات، قاعدة التصنيفات (Garden/Pauwels/AO-OTA)، واجهة مراجعة محلية.

---

*Built for the orthopaedic translation workflow — Manjaro ready, privacy first.*
