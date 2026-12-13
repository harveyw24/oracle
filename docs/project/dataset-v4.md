# Dataset v4: generator v2 binders

> Superseded by [dataset v5](dataset-v5.md). Binder ids in this note (dev-xx, hard-xx, hold-xx, f0x) are retired; v5 maps them to d01-d18 and h01-h06.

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
`US-SPONSOR` is modeled. The start-up records (branch `records`) are generated for f01 to f05 and dev-16 to dev-19 only (`records=True` on the spec); dev-01 to dev-15, hard and holdout are unchanged. 16 document types: IRB roster, sample CRF and questionnaire, participant instructions, advertisement, budget, insurance certificate, clinical trial agreement and IRB services agreement, pharmacy manual, drug and supplies shipment records, emergency unblinding procedure, IRT and EDC manuals, system training log, site selection and initiation reports, IP label sample, FDA IND acknowledgment copy and certificate of analysis. Eight checks cover six of them (see [the sources](../research/verified/essential-records-sources.md)); the rest are modeled. Appendix C now reads 16 checked, 10 modeled, 1 not generated (row 50, the EHR assessment) and 28 out of scope.

| id | world | start-up defects |
| --- | --- | --- |
| f01 | nih IND | advertisement revised after approval, label without the caution statement |
| f02 | florence IND | none; redline CTA draft and a prior-year roster as traps |
| f03 | flat IND | new PI has no EDC training record |
| f04 | nih non-IND | unapproved advertisement |
| f05 | florence IND | roster without a nonscientist |
| dev-16 | florence IND | none (clean), redline CTA draft trap |
| dev-17 | nih IND | four-member roster, missing CTA, EDC access before training |
| dev-18 | flat non-IND | no unaffiliated member, CTA not countersigned, no IRT training, no unblinding procedure |
| dev-19 | florence IND | unapproved advertisement, label without caution, no unblinding procedure, PI access before training |

Limits: the three missing-record checks fire only when the binder holds some start-up record, so a binder with none reports none of them. No generated study is open-label. Roster gender and profession mix (56.107(b)) is not modeled.

## Haiku calibration
Naive Haiku sessions at `/home/harveywang/Projects/oracle-harder/runs/gen-<id>`. Every false positive was read as a possible generator bug; see `learnings.md` for the flaws they exposed.
