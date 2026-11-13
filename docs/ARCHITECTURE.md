# المعمارية — ARCHITECTURE

## نظرة عامة

منظومة Local-First تعمل بالكامل على جهازك (Manjaro). لا توجد أي مكوّن سحابي،
ولا تُرسل أي نص أو قاعدة مصطلحات إلى الخارج. التبعيات الثقيلة (نماذج التضمين،
PyMuPDF، openpyxl) اختيارية تماماً؛ النواة تعمل بـ Python القياسي.

```mermaid
flowchart LR
    subgraph sources["المصادر"]
        PDF["PDF / DOCX / TXT<br/>EN + AR"]
        GL["مساردك الحالية<br/>CSV / TMX"]
    end
    subgraph core["النواة ortho_kts"]
        EXT["extraction<br/>pdf_extract"]
        SEG["segmentation<br/>segment + ar_normalize"]
        ALI["alignment<br/>similarity · lexicon · embedder · aligner"]
        TER["terminology<br/>extract + store"]
        STO["storage<br/>schema.sql + db"]
        QA["qa<br/>report"]
        EXP["export<br/>tmx · tbx · xliff2 · tables"]
    end
    DB[("SQLite")]
    OUT["TMX · TBX · XLIFF · CSV/XLSX · HTML"]
    PDF --> EXT --> SEG --> ALI --> STO --> DB
    GL --> ALI
    ALI --> TER --> STO
    STO --> EXP --> OUT
    STO --> QA --> OUT
```

## القرارات المعمارية

### 1. طبقة مفهومية (Concept-oriented)
التمييز بين **المفهوم** (`concepts`, ISO 704/1087) و**التسمية** (`terms`) هو ما
يمنع تشتت المترادفات: «النخر اللاوعائي» و«التنخر العظمي» و«موت العظم» تلتقي في
مفهوم واحد بتصنيف preferred/synonym — والقرار النهائي للمراجع البشري دائماً.

### 2. المحاذاة الديناميكية مع انحلال رشيق
- **مع نموذج تضمين** (`[semantic]`): مزيج 0.45 معجمي + 0.45 دلالي + 0.10 أرقام.
- **بدونه**: القاموس الثنائي البذري (`alignment/lexicon.py`) + مطابقة الأرقام —
  وهذه نقطة ربط **مساردك الحالية** عبر `BilingualLexicon.from_csv(...)`.
- خوارزمية DP تسمح 1:1 و 1:N و N:1؛ الدمج الضعيف ممنوع تحت `floor` فيظهر كـ
  UNALIGNED معلم للتدقيق بدل تلويث الذاكرة الترجمية.

### 3. الحالة إلزامية (PROVEN / UNPROVEN / BLOCKED)
لا شيء يدخل «السجل المحمي» إلا بقرار بشري. كل انتقال حالة يُدوَّن في
`corrections` (حلقة التصحيح المستمرة) ويُعاد تطبيقه آلياً لاحقاً.

### 4. Provenance كامل
`segments` يحمل `sentence_id` (نمط `BOOK_P####_S####`) و`page` و`bbox_json`
و`section_path`؛ `alignments` و`terms` ترتبط به مباشرة. أي معلومة بلا مصدر
لا تصل إلى المخرجات النهائية.

### 5. صيغ تبادل قياسية
TMX 1.4b للذاكرة، TBX-Basic (ISO 30042) للمسرد، XLIFF 2.0 لجولة المراجعة مع
أدوات CAT، CSV/XLSX للجداول. خصائص المشروع (alignment id، الثقة، الحالة)
مضمّنة كخصائص TMX وملاحظات TBX كي لا تضيع في التبادل.

## حدود النسخة الحالية (مقصودة)

- استخراج PDF يعطي كتل نصية + bbox؛ فهم التخطيط العميق (أعمدة مزدوجة معقدة)
  موضع Docling/Marker لاحقاً.
- كشف تعارض المترادفات (`blocked_conflicts`) مبسط: 3+ مترادفات عربية أو غلبة
  أقل من 50% → BLOCKED للمراجعة.
- لا واجهة رسومية بعد؛ المراجعة عبر تقرير HTML + أوامر `set-status`.
