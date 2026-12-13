# Graph audit MVP

The graph audit runs through the same PDF extraction and recommendation workflow as `oracle audit`. It loads a versioned requirement profile, projects typed document facts into a NetworkX graph, and evaluates the selected rules. Each rule binds records, follows their relationships through shared values, and tests for dates, conflicts, or missing matches. Findings use the existing severity registry and action text.

## Run the workflow

```sh
uv run oracle graph-profiles
uv run oracle audit data/dev/dev-04/binder --profile auto --as-of 2026-12-10 --activation-date 2027-01-05 --json
uv run oracle audit data/dev/dev-11/binder --profile us-non-ind --as-of 2026-11-28 --activation-date 2027-01-01 --json
uv run oracle eval --system graph --split dev
```

| Profile | Scope |
| --- | --- |
| `us-ind` v1 | US single-site, sponsor-led interventional drug study under an IND. Within this scope, `auto` selects this profile from a protocol with a recognizable IND number. |
| `us-non-ind` v1 | US single-site interventional drug study already confirmed to run without an IND. Select explicitly. The profile omits the current IND-only 1572, investigator brochure, and financial disclosure checks. |

Auto selection asks for confirmation when the protocol lacks positive IND evidence. The workflow also flags a non-IND selection that conflicts with the extracted protocol or a binder containing more than one extracted protocol number. Folder names and layouts are independent of the profile. Omitting `--profile` uses the existing audit verifier.

The JSON report records the profile version, supporting files for its selection, rule coverage, and recommendations with requirement sources. The existing `run_audit(..., profile=ProfileId.AUTO)` entry point gives an agent the same report. When extraction fails on any PDF, graph verification defers rules that rely on absence and marks the report incomplete. Other results in that report are provisional. Current evidence links point to files. Page and quote provenance depends on the extraction workstream.

## Research and add a profile

1. Define the jurisdiction, study type, site scope, and lifecycle stage. Document the primary sources and distinguish regulation, guidance, sponsor policy, and study-specific requirements. The initial profiles reuse the repository's researched activation policy. [Verified binder structure](../research/verified/ebinder-structure.md) · [Verified failure modes](../research/verified/failure-modes.md) · [FDA Form 1572 guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/frequently-asked-questions-statement-investigator-form-fda-1572)
2. Map document concepts to `DocType` and standard terms where a match is established. Keep source-backed mappings in `src/oracle/graph/profiles.py`. The MVP maps a subset to NCI's CDISC TMF terminology. [Published terminology](https://evs.nci.nih.gov/ftp1/CDISC/TMF/TMF%20Terminology.txt)
3. Project each necessary relationship from typed facts in `src/oracle/graph/projection.py`. Add or reuse rule patterns in `src/oracle/graph/requirements.py`. Give each new rule a check ID defined in `src/oracle/definitions.py`, with its sources, applicability and action. Use the current protocol to determine study-specific obligations such as equipment needs.
4. Register the profile and define how the audit recognizes it or asks the coordinator to confirm it. Keep separate supported profiles for distinct obligations. Device and observational studies need their own source review and cases.
5. Add clean and defective examples with independently declared findings. Replay the dev set with graph verification and run the same cases through the existing verifier when checking parity. Inspect the ranked JSON and trace the source file for at least one finding.

The dev replay uses the fixture's declared study type to supply scope. This isolates graph verification from profile selection and PDF extraction. The audit command exercises selection and extraction. Verify them separately when diagnosing a miss. Laboratory checks currently use laboratories listed on Form 1572. A non-IND binder needs a separate source mapping for laboratory relationships. Track protocol obligations and study types beyond the implemented checks in the research notes.
