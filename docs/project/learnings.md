# Learnings and gotchas

- **Ollama structured output skips optional keys.** With a normal Pydantic schema, qwen3.5:9b left out whole Form 1572 sections (labs, IRB, signature). `strict_schema` in `src/oracle/llm.py` makes every key required but nullable, which forces the model to emit each field. Bedrock and OpenAI need the same shape.
- **LLMs decorate values.** The protocol version came back as "2.0 (Amendment 1)" and the protocol number with the title appended. `version_key` takes only the first dotted number. Normalize in code, not with prompt instructions.
- **A field named `date` shadows `datetime.date`** in Pydantic models under Python 3.14 annotations, and model construction fails. The signature field is `signed_date`.
- **Visible "synthetic" banners leak into extraction.** PyMuPDF returns footer text first on each page. Keep synthetic labels in PDF metadata.
- **reportlab is deterministic only with `rl_config.invariant = 1`.** Without it, timestamps and IDs change every run.
- **Combining defects can make one unobservable.** Example: with no IRB approval at all, a consent-version mismatch has nothing to compare against. Do not combine `irb_ack_only` or `drop_irb_approval` with `consent_unapproved` in one binder. The oracle agreement check catches this.
- **Codex CLI default model may be unavailable.** `~/.codex/models_cache.json` lists usable slugs.
- **`claude -p --json-schema` returns the object under `structured_output`.** Run it from a temporary directory so the project's CLAUDE.md does not leak into the baseline.
- **Filenames keyed on last name collide.** Two staff named Harris overwrote each other's PDFs in hold-04 and corrupted holdout truth. `dataset.make` now refuses duplicate paths.
- **Defects that shift one date break the timeline around it.** Moving an IRB approval earlier made it predate the protocol version it approves. Coherence needs a validator over the whole world, not care in each defect.
