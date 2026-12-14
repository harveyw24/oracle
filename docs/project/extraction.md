# Extraction

Extraction turns a binder's PDFs into typed facts. It is the only LLM step in the binder audit workflow. Everything after it (applicability, dates, identity, severity, ranking) is deterministic code.

Extraction versions have their own numbering (v1 to v5.4), apart from agent versions. `AgentVersion.extraction` in `src/oracle/agents.py` names the variant an agent version reads with, and each agent version's changelog on the Evaluations tab records the extractor change it shipped with. The variants are defined in `src/oracle/extract.py` (`VARIANTS`).

## How it works

1. **Pages to text.** `read_pdf` reads each PDF with PyMuPDF and joins the pages as `--- page N ---` blocks. A PDF with no text layer is unreadable to PyMuPDF. From v3 on, `oracle.ocr.add_text_layers` first runs local OCR (rapidocr, 330 dpi) on image-only PDFs and writes the result as a hidden text layer, so extraction and the agent's page tools read the same text. A password-protected or still-empty PDF is recorded in `Extraction.errors`, not guessed at. From v4 on, a date whose year wraps onto the next line of a table cell is rejoined (`rejoin_wrapped_dates`).
2. **Document type.** The model picks one `DocType` from a description of each type. Up to v5 this is one call per document on the first 3,000 characters. From v5.1, 40 documents go to a call (path and first 1,500 characters each), and any path the answer omits falls back to a single call. Some types have a second, narrower question (`refine`) so a broad type such as `other` can resolve to a newer type.
3. **Field extraction.** The model fills the Pydantic fact model for that type in `src/oracle/documents.py`. The model's JSON schema is passed to the Claude CLI with `--json-schema`, so the answer is schema-bound. The first 80,000 characters of text are sent. A document typed `other` is read into a generic record from v5. From v5, fields the checks read are marked "Needed by the checks" in the schema, and a core field returned as null is flagged to the agent.
4. **Normalizers.** `normalize_document` in `src/oracle/binder.py` fixes messy values in code, not in prompts. A name plus a date in a signature field counts as signed. A delegation log with no entries becomes `Other`. A non-English consent form becomes a translation. A sponsor task matrix that names investigators allows the PI and sub-investigators alike.
5. **Checks.** Rules read the typed facts and nothing else. Identical requests are cached on disk by system prompt, prompt, schema and effort, so rerunning a variant on a binder already read costs nothing.

### Worked example

Dev binder p05 of `data/v4`, `Tab 06 - Study Personnel/Licenses/Edwin Davis License.pdf`, read by v4 with Haiku 5.5. The page text is:

```
--- page 1 ---
STATE OF MN — BOARD OF MEDICINE
LICENSE VERIFICATION
Licensee
Edwin A. Davis, MD
License Type
Physician and Surgeon (MD)
License Number
MN-565132
License State
MN
Status
Active
Original Issue Date
May 3, 2012
Expiration Date
April 29, 2028
Disciplinary Actions
None on record
Verification generated November 12, 2026 from the Board's online licensee lookup.
Page 1 of 1
```

The classifier returns `medical_license`. The extractor fills `MedicalLicense`:

| Field | Value | Read by checks |
| --- | --- | --- |
| `person_name` | Edwin A. Davis, MD | yes |
| `license_number` | MN-565132 | no |
| `state` | MN | yes |
| `status` | Active | no |
| `issue_date` | 2012-05-03 | no |
| `expiration_date` | 2028-04-29 | yes |

The check `license.expired` (`checks/investigators.py`) reads `expiration_date` only. Activation is 2026-12-21 and the audit date is 2026-11-12. The license expires 495 days after activation, which is beyond the 90-day warning window, so neither `license.expired` nor `license.expiring_soon` fires. Had the model read the year wrong, the same code path would have raised a finding. That is why a wrong value is worse than null.

## Versions

Measured effect comes from saved runs in `runs/extraction-quality/` (untracked). Dataset v4 dev p03 p05 p14 is 442 documents. Accuracy columns are classification, then field accuracy, then required fields read as null. "Not measured" means no saved run of that variant.

| Extraction | Introduced in agent | What changed | Measured effect |
| --- | --- | --- | --- |
| v1 | v1 | Baseline. One description per type, classification on the first 3,000 characters, fact model as schema, values as returned. | Not measured |
| v2 | v4 | Descriptions say what unblinding procedures, delegation logs, training logs, calibration certificates, budgets, agreements and lab certificates are not. A printed or italic name with a date counts as a signature. Normalizers mark such signatures signed and treat an empty delegation log as no log. | Not measured |
| v3 | v5 | Local OCR text layer for image-only PDFs. Temperature and usage logs are typed `other`. | On 90 dev scans, OCR matched 97.5% of words and 97.3% of numeric tokens. Agent v4 raised 23 false positives from scans read as empty, and one remained with OCR. Saved run on data/v3 dev k02-k18 (1,613 documents, Haiku, cache read, 28 documents uncached): 98.4% / 93.2% / 95 nulls. |
| v4 | v6 | Wrapped dates rejoined. Two-step classification (extra question only for `other`, sponsor requirements, IP handling, shipment records). New types: sponsor delegation task matrix, IP accountability ledger. Schema note on the delegation log Start column. | Fresh Haiku run: 94.6% / 93.4% / 6 nulls, 980 calls, $0.68, 582 s. Cold price on m01-m06: $0.146 per binder, $0.054 above v3. |
| v5 | v6.3 | New system and document prompts (wrong beats null, find fields by meaning, never infer). Classify by what a document is, not what it is about. Core fields flagged. Generic record for `other`. Extractor notes. Low effort. | Fresh Haiku run: 94.8% / 93.7% / 7 nulls, 983 calls, $0.71, 536 s. Notes sat on a wrong or missing field only 4 to 9% of the time. |
| v5.1 | v6.4 | Batched classification (40 per call, per-document fallback). Notes off. Shorter system prompt. | Not measured. The nearest arm, v5 with batching and notes still on, scored 96.8% / 94.7% / 7 nulls with 557 calls and $0.32. |
| v5.2 | v6.5 | Document types for protocol deviation log and IRB correspondence log. Sponsor requirements gain the deviation reporting window. An `other` document that states such a window is reread as sponsor requirements. | Not measured |
| v5.3 | v6.6 | Document types for task credential and activity log. Sponsor requirements gain credential rules (credential, task, months until reissue). | Not measured |
| v5.4 | v7 | Consent forms record component (main, assent, parental permission, translation, short form) and language. | Not measured |

### Extraction arms

Fresh extraction of dataset v4.1 dev p03 p05 p14 through the harness path (details in `results.md`, "Extraction arms").

| Arm | Classification | Field accuracy | Calls | Cost |
| --- | ---: | ---: | ---: | ---: |
| v4, Haiku | 94.6% | 93.4% | 980 | $0.68 |
| v5 low, Haiku | 94.8% | 93.7% | 983 | $0.71 |
| v5 batch, Haiku | 96.8% | 94.7% | 557 | $0.32 |
| v5 low, Sonnet | 97.3% | 94.1% | 987 | $9.33 |

Batch classification is the best Haiku arm on every measure and the cheapest, which is why v5.1 adopts it. Sonnet costs 13 times the batch arm for half a point of classification, so extraction stays on Haiku.

## Measure an extraction version

The quality monitor compares each extracted document with its truth document. It is a monitor, not a benchmark, and it never reads holdout unless asked.

```bash
uv run python -m oracle.diagnose quality --data data/v4 --split dev --binders p03 p05 p14 \
  --variant v5.4 --extraction-model claude:claude-haiku-5-5 --fresh --label x-v5.4-haiku
```

`--fresh` extracts into an empty temporary cache and records cost and seconds. Without it the command reads the extraction cache and lists uncached documents as misses. The run is saved to `runs/extraction-quality/<label>.json`. It reports classification confusion, field match rates per type, missing and spurious values, nulls in fields the rules read, and the findings each misread document would change. See the "Extraction quality" section of `eval-runbook.md` for the matching rules.

No quality run exists for v1, v2 and v5.1 to v5.4. Running all seven variants (those six plus v3, so every variant has a run on the same binders) on dev p03 p05 p14 with Haiku 5.5 costs about $3 in total. Run `--fresh` and compare against the table above.
