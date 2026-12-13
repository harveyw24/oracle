from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, computed_field

from oracle.checks import audit
from oracle.context import AuditContext
from oracle.documents import Document
from oracle.extract import extract_binder
from oracle.findings import Finding
from oracle.graph.profiles import ProfileId, requirement_source
from oracle.graph.workflow import GraphCoverage, verify_binder
from oracle.llm import LLM

ACTIONS = {
    "irb.approval_missing": "Obtain and file the IRB approval letter for the protocol.",
    "irb.protocol_version_not_approved": "Confirm the protocol version in use and file its IRB approval.",
    "irb.consent_version_not_approved": "Confirm the consent version in use and file its IRB approval.",
    "irb.approval_expired": "Confirm current IRB coverage and file documentation covering planned activation.",
    "irb.approval_expiring_soon": "Check the continuing-review deadline with the IRB and plan any required renewal.",
    "form1572.missing": "Obtain and file the investigator's signed and dated Form FDA 1572.",
    "form1572.unsigned": "Ask the investigator to sign and date Form FDA 1572 and file the completed copy.",
    "form1572.subinvestigator_not_listed": "Reconcile the delegated sub-investigator with Section 6 of Form FDA 1572.",
    "form1572.lab_not_listed": "Confirm the laboratories used for the study and update Form FDA 1572 section 4.",
    "delegation.authorized_after_start": "Ask the PI to review duties performed before authorization and document it.",
    "delegation.task_outside_role": "Remove the investigator-only task or delegate it to a qualified investigator.",
    "form1572.irb_mismatch": "Reconcile the IRB listed on Form FDA 1572 with the issuing IRB on the approval letter.",
    "protocol.missing": "Obtain and file the current protocol.",
    "protocol.signature_missing": "Obtain and file the PI-signed signature page for the current protocol version.",
    "pi.identity_mismatch": "Confirm the current PI with the sponsor and reconcile the conflicting records.",
    "cv.missing": "Obtain and file the investigator's CV.",
    "cv.stale": "Request a current investigator CV under the sponsor's currency policy.",
    "cv.unsigned": "Request a signed and dated copy of the investigator's CV.",
    "license.missing": "Obtain and file the investigator's current medical license for the site's state.",
    "license.expired": "Obtain renewed license documentation that covers planned activation.",
    "license.state_mismatch": "Verify the investigator's licensure in the site's state and file the correct record.",
    "license.expiring_soon": "Schedule license renewal and request updated documentation when issued.",
    "financial_disclosure.missing": "Obtain and file the investigator's financial disclosure form.",
    "delegation.log_missing": "Obtain and file the site's delegation of authority log.",
    "delegation.pi_authorization_missing": "Ask the PI to verify the delegation and document the authorization date.",
    "delegation.pi_authorization_pending": "Ask the PI to initial and date the entry soon.",
    "training.gcp_missing": "Obtain the staff member's GCP certificate or arrange training and file the certificate.",
    "training.gcp_expired": "Arrange GCP refresher training and file a certificate valid at activation.",
    "training.gcp_expiring_soon": "Schedule GCP refresher training before the certificate expires.",
    "training.protocol_missing": "Verify training on the current protocol and file the record or arrange training.",
    "training.protocol_version_outdated": "Arrange current-protocol training and file the training record.",
    "training.after_delegation_start": "Verify the dates and ask the PI to review duties performed before training.",
    "lab.certificate_missing": "Obtain and file the laboratory's certification for the testing location.",
    "lab.certificate_expired": "Obtain a current certificate from the laboratory that covers planned activation.",
    "lab.certificate_expiring_soon": "Confirm the renewal timeline with the lab and request the updated certificate.",
    "lab.certificate_type_insufficient": "Request a Compliance or Accreditation certificate for the lab.",
    "lab.normal_ranges_incomplete": "Request ranges that cover every protocol test the laboratory performs.",
    "lab.normal_ranges_missing": "Request and file the laboratory's reference ranges for study tests.",
    "lab.identity_mismatch": "Verify the testing location and reconcile Form FDA 1572 and the laboratory certificate.",
    "equipment.calibration_missing": "Obtain and file the calibration record for the protocol-required equipment.",
    "equipment.calibration_overdue": "Arrange calibration by activation and file the updated record.",
    "equipment.calibration_due_soon": "Schedule calibration before the due date and file the updated record.",
    "equipment.id_mismatch": "Verify the asset identifier and reconcile the inventory with the calibration record.",
    "irb.site_mismatch": "Obtain the IRB approval issued for this site, or confirm the IRB covers it, and file it.",
    "form1572.signer_mismatch": "Have the section 1 investigator sign and date Form FDA 1572 and file the new copy.",
    "form1572.protocol_mismatch": "Obtain a Form FDA 1572 that names this protocol and file it.",
    "training.before_irb_approval": "Confirm when the amendment took effect and have the PI review any earlier use.",
    "identity.staff_name_mismatch": "Confirm the staff member's legal name and correct the record that disagrees.",
    "lab.normal_ranges_wrong_lab": "Obtain the normal ranges for the laboratory on Form FDA 1572 and file them.",
    "document.version_missing": "Obtain the document with its version and date, or ask the sponsor to reissue it.",
    "ib.missing": "Request and file the current Investigator's Brochure from the sponsor.",
}


class Recommendation(Finding):
    action: str
    requirement_source: str | None = Field(default=None, exclude_if=lambda value: value is None)
    provisional: bool = Field(default=False, exclude_if=lambda value: not value)

    @computed_field
    @property
    def priority(self) -> str:
        return self.tier.name


class AuditReport(BaseModel):
    model: str
    context: AuditContext
    documents_extracted: int
    extraction_errors: dict[str, str]
    recommendations: list[Recommendation]
    graph: GraphCoverage | None = Field(default=None, exclude_if=lambda value: value is None)
    documents: list[Document] = Field(default=[], exclude=True)

    @computed_field
    @property
    def status(self) -> Literal["complete", "incomplete"]:
        graph_issue = self.graph and (self.graph.issue or self.graph.selection.issue)
        return "incomplete" if self.extraction_errors or graph_issue else "complete"


def run_audit(
    binder: Path, context: AuditContext, llm: LLM, *, workers: int = 4, profile: ProfileId | None = None
) -> AuditReport:
    if not binder.is_dir():
        raise ValueError(f"Binder is not a directory: {binder}")
    extracted = extract_binder(llm, binder, workers=workers)
    if not (extracted.documents or extracted.errors):
        raise ValueError(f"Binder contains no PDFs: {binder}")
    graph = None
    if profile is not None:
        findings, graph = verify_binder(extracted.documents, context, profile, extraction_complete=not extracted.errors)
    else:
        findings = audit(extracted.documents, context) if extracted.documents else []
    return AuditReport(
        model=llm.name,
        context=context,
        documents_extracted=len(extracted.documents),
        extraction_errors=dict(sorted(extracted.errors.items())),
        graph=graph,
        documents=extracted.documents,
        recommendations=[
            Recommendation(
                **finding.model_dump(),
                action=ACTIONS[finding.check],
                requirement_source=requirement_source(finding.check) if graph else None,
                provisional=graph is not None and bool(extracted.errors),
            )
            for finding in findings
        ],
    )
