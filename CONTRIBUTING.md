# Contributing

Project language: Arabic-first documentation, English code identifiers.

## Ground rules

1. **Local-First is non-negotiable** — no network calls in the core; heavy
   models stay optional extras.
2. **Human-in-the-loop** — the engine never auto-promotes anything to
   `PROVEN`; every automatic suggestion enters as `UNPROVEN`.
3. **Provenance or it didn't happen** — new record types must carry source
   book/edition/page/sentence references.
4. **Standards** — TMX 1.4b, TBX-Basic (ISO 30042), XLIFF 2.0, ISO 704/1087
   for the concept layer.

## Development

```bash
pip install -e ".[dev]"
python -m pytest tests -v
python scripts/run_pilot.py   # end-to-end smoke test
```

## Workflow

Small PRs, one feature each. New aligner/terminology behaviour requires a
test with a realistic orthopaedic EN–AR pair. Changes to `schema.sql` need a
migration note in the PR description (the DB is local; `PRAGMA user_version`
bump + ALTER script under `scripts/migrations/`).
