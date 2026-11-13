-- Orthopaedic Knowledge & Translation System — unified SQLite schema
-- Every record carries provenance (book, edition, page, sentence id) and a
-- strict status: PROVEN | UNPROVEN | BLOCKED.

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS books (
    book_id    INTEGER PRIMARY KEY,
    book_code  TEXT NOT NULL UNIQUE,          -- e.g. CAMPBELL, MILLER, SAMPLE
    title_en   TEXT,
    title_ar   TEXT,
    edition    TEXT,
    year       INTEGER,
    isbn       TEXT,
    license    TEXT,                          -- e.g. "owned-copy", "CC BY"
    notes      TEXT
);

CREATE TABLE IF NOT EXISTS documents (
    doc_id     INTEGER PRIMARY KEY,
    book_id    INTEGER NOT NULL REFERENCES books(book_id),
    role       TEXT NOT NULL CHECK (role IN ('source', 'target')),
    lang       TEXT NOT NULL,                 -- 'en' | 'ar'
    file_path  TEXT,
    file_hash  TEXT,
    born_digital INTEGER DEFAULT 1,            -- 0 when OCR path was needed
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS segments (
    segment_id   INTEGER PRIMARY KEY,
    doc_id       INTEGER NOT NULL REFERENCES documents(doc_id),
    sentence_id  TEXT NOT NULL UNIQUE,         -- e.g. SAMPLE_P0001_S0002
    text         TEXT NOT NULL,
    text_norm    TEXT NOT NULL DEFAULT '',
    lang         TEXT NOT NULL,
    page         INTEGER,
    bbox_json    TEXT,                         -- [x0, y0, x1, y1] when from PDF
    section_path TEXT,                         -- e.g. "Ch04/Femoral Head/Anatomy"
    para_index   INTEGER,
    sent_index   INTEGER,
    kind         TEXT NOT NULL DEFAULT 'body'  -- body | caption | table_cell | footnote
);

CREATE TABLE IF NOT EXISTS alignments (
    alignment_id   INTEGER PRIMARY KEY,
    src_segment_ids TEXT NOT NULL,             -- JSON array of sentence_id
    tgt_segment_ids TEXT NOT NULL,             -- JSON array of sentence_id
    book_id        INTEGER REFERENCES books(book_id),
    align_type     TEXT NOT NULL
                   CHECK (align_type IN ('1:1','1:2','1:3','2:1','3:1',
                                         'UNALIGNED_SRC','UNALIGNED_TGT')),
    confidence     REAL NOT NULL DEFAULT 0,
    breakdown_json TEXT,
    status         TEXT NOT NULL DEFAULT 'UNPROVEN'
                   CHECK (status IN ('PROVEN','UNPROVEN','BLOCKED')),
    reviewer       TEXT,
    reviewed_at    TEXT,
    notes          TEXT,
    created_at     TEXT DEFAULT (datetime('now'))
);

-- Concept-oriented layer (ISO 704 / ISO 1087): a concept groups designations.
CREATE TABLE IF NOT EXISTS concepts (
    concept_id    TEXT PRIMARY KEY,            -- e.g. C-000001
    subject_field TEXT,
    definition    TEXT,
    definition_lang TEXT,
    related_json  TEXT,                        -- [{"rel":"is-a","target":"C-..."}]
    external_json TEXT,                        -- SNOMED CT / ICD / AO-OTA codes
    status        TEXT NOT NULL DEFAULT 'UNPROVEN'
                  CHECK (status IN ('PROVEN','UNPROVEN','BLOCKED')),
    created_at    TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS terms (
    term_id       INTEGER PRIMARY KEY,
    concept_id    TEXT NOT NULL REFERENCES concepts(concept_id),
    lang          TEXT NOT NULL,               -- 'en' | 'ar'
    term_text     TEXT NOT NULL,
    term_norm     TEXT NOT NULL,
    term_type     TEXT NOT NULL DEFAULT 'fullForm'
                  CHECK (term_type IN ('fullForm','shortForm','abbreviation','variant')),
    part_of_speech TEXT,
    is_preferred  INTEGER NOT NULL DEFAULT 0,
    status        TEXT NOT NULL DEFAULT 'UNPROVEN'
                  CHECK (status IN ('PROVEN','UNPROVEN','BLOCKED')),
    source        TEXT,                        -- free provenance note
    alignment_id  INTEGER,                     -- soft provenance pointer (no FK:
                                               -- may reference alignments archived elsewhere)
    confidence    REAL,
    reviewer      TEXT,
    reviewed_at   TEXT,
    created_at    TEXT DEFAULT (datetime('now')),
    UNIQUE (concept_id, lang, term_norm)
);

-- Persistent correction loop: every human fix is journaled and re-applied.
CREATE TABLE IF NOT EXISTS corrections (
    correction_id INTEGER PRIMARY KEY,
    entity        TEXT NOT NULL CHECK (entity IN ('alignment','term','concept','segment')),
    entity_id     TEXT NOT NULL,
    field         TEXT NOT NULL,
    old_value     TEXT,
    new_value     TEXT,
    reviewer      TEXT,
    created_at    TEXT DEFAULT (datetime('now'))
);

-- QA flags raised by the alignment/terminology engines.
CREATE TABLE IF NOT EXISTS qa_flags (
    flag_id      INTEGER PRIMARY KEY,
    alignment_id INTEGER REFERENCES alignments(alignment_id),
    flag_type    TEXT NOT NULL
                 CHECK (flag_type IN ('LOW_CONFIDENCE','SUSPECTED_OMISSION',
                                      'SUSPECTED_ADDITION','TERM_CONFLICT',
                                      'BIDIRECTIONAL_MISMATCH')),
    detail       TEXT,
    resolved     INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_segments_doc  ON segments(doc_id);
CREATE INDEX IF NOT EXISTS idx_segments_norm ON segments(lang, text_norm);
CREATE INDEX IF NOT EXISTS idx_align_status  ON alignments(status);
CREATE INDEX IF NOT EXISTS idx_terms_norm    ON terms(lang, term_norm);
CREATE INDEX IF NOT EXISTS idx_terms_status  ON terms(status);
CREATE INDEX IF NOT EXISTS idx_terms_concept ON terms(concept_id);
CREATE INDEX IF NOT EXISTS idx_flags_align   ON qa_flags(alignment_id);
