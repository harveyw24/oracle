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
- **Unreadable PDFs can look like missing records.** Exclude failed extractions from the checker and mark the resulting report incomplete. Textless PDFs need a searchable copy or OCR before the audit can use them.
- **Calibration class recall currently counts wrong-severity detections.** Combine judge matches with the confusion counts to measure severity-correct recall, and report completion against the intended dev binder list so partial runs do not inflate results.
- **A clean truth replay can preserve a shared assumption.** The verifier and generator both gave later IRB letters a new continuing-review clock. Independent case and requirement review belong alongside exact label agreement.
- **Whole-binder structured output can run long on local models.** Bound the findings array and field lengths as well as generation. Count a truncated response as incomplete until a retry yields usable JSON.
- **Strip JSON Schema annotations without stripping property names.** The original `strict_schema` removed properties literally named `title`, which dropped titles from the historical local calibration reports. Schema traversal now preserves field names.
- **An LLM judge can cover every index and still assign the wrong prediction.** On dev-03 it supplied the expected IRB mismatch in its rationale even though the cited Qwen3.5 prediction was about the Investigator's Brochure. Review label matching against the original predictions and make the next grader return a verifiable quote from the prediction.
- **The local Codex model cache includes models the CLI account cannot invoke.** The directory smoke succeeded with GPT-5.6 Terra. The same ChatGPT account rejected GPT-6.2 Sol and GPT-6.1 Sol for grading.

- Graph audit treats a missing IND number as unknown. Use an explicit profile for a confirmed non-IND study. Truth replay supplies the declared scope from the fixture so the verifier can be measured independently of profile selection.
