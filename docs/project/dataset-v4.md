# Dataset v4: generator v2 binders

Branch `generator-v2`. Five dev binders (f01-f05) built to exercise realism, equipment and lab scope, sponsor-specific requirements, a PI change cascade, non-IND studies and an amendment cascade. Truth diagnosis (`uv run python -m oracle.diagnose --split dev+hard`) reports every expected finding with 0 extras (92/92 with f01-f05).

## World rules (fail generation)
Enforced in `synth/validate.py` (`clean_world_violations`, `violations`, `log_violations`, `equipment_violations`) and `synth/lint.py` (defect-overlap claims). Examples: IB edition before the first IRB approval; procedure-implied equipment equals the asset list; BP monitor exists when its task is delegated; unique asset ids and serials; protocol tests covered by lab analytes; CLIA state prefix; correspondence order; protocol signed before IRB approval of that version; no training after leaving; temperature-log initials belong to someone delegated that day.

## Longer documents
Protocols (TOC, abbreviations, sections 14-20), IBs and consent forms carry Ollama `qwen3.5:9b` prose cached under `synth/corpus/*.json` (32 sections per product, reviewed, screened by `FORBIDDEN` and `SPECIFICS`). Generation never calls Ollama. Letters, rosters, contact lists and logs are code-set.

## Binders
| id | world | defects | traps |
| --- | --- | --- | --- |
| f01 | nih IND | missing BP monitor calibration, central ranges missing an analyte, waiver certificate for nonwaived tests, sponsor 12-month CV rule | poc_lab, name_variants, departed_staff, unsigned 1572 copy |
| f02 | florence IND | none (clean) | OMB-expired 1572 edition, R2 GCP course, lenient sponsor CV, poc lab, name variants, departed pharmacist, unlisted staff files, superseded ranges |
| f03 | flat IND | PI change cascade | archive CV, name variants, departed coordinator, poc lab |
| f04 | nih non-IND | unapproved consent, late authorization, license from another state | poc lab, name variants, lab alias |
| f05 | florence IND | sponsor 24-month GCP rule, amendment trained before approval, overdue calibration, lab missing from 1572 | R2 GCP course, unlisted staff files, superseded ranges |

## Sponsor module
A filed `SponsorRequirements` document overrides CV age and GCP validity through `oracle.sponsor.apply_sponsor`. Wet-ink delegation signatures and lab manual version rules are not built.

## Appendix C coverage
Added `US-SPONSOR` (modeled). The other 13 not-generated record types remain not generated: this branch did not add IRB roster checks, sample CRFs, participant materials, insurance, IP shipping or decoding records as checkable facts. Letters and rosters exist as noise documents only.

## Haiku calibration
Naive Haiku sessions at `/home/harveywang/Projects/oracle-harder/runs/gen-<id>`. Every false positive was read as a possible generator bug; see `learnings.md` for the flaws they exposed.
