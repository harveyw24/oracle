"""Defects and traps. A defect edits the truth documents and returns the findings it must cause.

Targets name a world entity: pi, subi, coordinator, nurse, pharmacist, lab_technician,
local_lab, central_lab, or asset0..asset3.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from pathlib import PurePosixPath

from pydantic import BaseModel

from oracle.binder import lab_key, person_key, version_key
from oracle.documents import (
    Address,
    ConsentForm,
    CurriculumVitae,
    DelegationEntry,
    DelegationLog,
    Document,
    EquipmentCalibration,
    FinancialDisclosure,
    Form1572,
    GcpCertificate,
    InvestigatorBrochure,
    IrbDetermination,
    IrbLetter,
    IrbReview,
    LabCertificate,
    LabNormalRanges,
    MedicalLicense,
    Protocol,
    ProtocolSignaturePage,
    Role,
    Signature,
    TrainingEntry,
    TrainingLog,
)
from oracle.synth.layouts import LAYOUTS
from oracle.synth.world import ROLE_TASKS, Lab, Person, World


class Expected(BaseModel):
    check: str
    subject: str


@dataclass
class Bench:
    world: World
    docs: list[Document]
    layout: str

    def path(self, slot: str, **fields) -> str:
        return LAYOUTS[self.layout][slot].format(**fields)

    def all[T: BaseModel](self, model: type[T], where: Callable[[T], bool] = lambda f: True) -> list[Document]:
        return [d for d in self.docs if isinstance(d.facts, model) and where(d.facts)]

    def one[T: BaseModel](self, model: type[T], where: Callable[[T], bool] = lambda f: True) -> T:
        found = self.all(model, where)
        assert len(found) == 1, f"expected one {model.__name__}, found {len(found)}"
        return found[0].facts

    def drop[T: BaseModel](self, model: type[T], where: Callable[[T], bool] = lambda f: True) -> None:
        doomed = self.all(model, where)
        assert doomed, f"nothing to drop for {model.__name__}"
        self.docs = [d for d in self.docs if d not in doomed]

    def person(self, target: str) -> Person:
        role = {"pi": Role.PRINCIPAL_INVESTIGATOR, "subi": Role.SUB_INVESTIGATOR}.get(target) or Role(target)
        return self.world.person(role)

    def lab(self, target: str) -> Lab:
        return self.world.labs[{"local_lab": 0, "central_lab": 1}[target]]

    def asset(self, target: str):
        return self.world.assets[int(target.removeprefix("asset"))]


def current[T: BaseModel](b: Bench, model: type[T]) -> T:
    version = "protocol_version" if model is ProtocolSignaturePage else "version"
    return max((d.facts for d in b.all(model)), key=lambda f: version_key(getattr(f, version)))


def irb_letter(b: Bench, review: IrbReview) -> Document:
    found = b.all(IrbLetter, lambda f: f.review == review)
    assert len(found) == 1, f"expected one {review} letter, found {len(found)}"
    return found[0]


def review_expiry_letter(b: Bench) -> IrbLetter:
    return max((d.facts for d in b.all(IrbLetter, lambda f: f.expiration_date)), key=lambda f: f.approval_date)


def operative_1572(b: Bench) -> Document:
    signed = b.all(Form1572, lambda f: f.signature.signed)
    assert len(signed) == 1, f"expected one signed Form1572, found {len(signed)}"
    return signed[0]


def is_person(p: Person) -> Callable:
    return lambda facts: person_key(getattr(facts, "person_name", None) or "") == person_key(p.name)


def subject(p: Person) -> str:
    return f"person:{person_key(p.name)}"


STUDY = "study"
DEFECTS: dict[str, Callable[[Bench, str], list[Expected]]] = {}
TRAPS: dict[str, Callable[[Bench, str], None]] = {}


def defect(fn):
    DEFECTS[fn.__name__] = fn
    return fn


def trap(fn):
    TRAPS[fn.__name__] = fn
    return fn


def expect(check: str, subject: str = STUDY) -> list[Expected]:
    return [Expected(check=check, subject=subject)]


# Study-level records


@defect
def drop_irb_approval(b: Bench, _: str) -> list[Expected]:
    b.drop(IrbLetter)
    for consent in b.all(ConsentForm):
        consent.facts.irb_approval_stamp_date = None
    return expect("irb.approval_missing")


@defect
def irb_ack_only(b: Bench, _: str) -> list[Expected]:
    doc = irb_letter(b, IrbReview.AMENDMENT)
    letter = doc.facts
    letter.determination = IrbDetermination.SUBMISSION_ACKNOWLEDGED
    letter.approval_date = letter.expiration_date = None
    letter.approved_protocol_version, letter.approved_consent_versions = None, []
    current(b, ConsentForm).irb_approval_stamp_date = None
    doc.path = doc.path.replace("Amendment_Approval", "Amendment_Submission").replace(
        "Amendment Approval", "Amendment Submission"
    )
    return expect("irb.protocol_version_not_approved") + expect("irb.consent_version_not_approved")


@defect
def irb_old_protocol(b: Bench, _: str) -> list[Expected]:
    irb_letter(b, IrbReview.AMENDMENT).facts.approved_protocol_version = b.world.protocol_versions[0][0]
    return expect("irb.protocol_version_not_approved")


@defect
def consent_unapproved(b: Bench, _: str) -> list[Expected]:
    consent = current(b, ConsentForm)
    consent.version, consent.irb_approval_stamp_date = "3.0", None
    consent.version_date = b.world.as_of - timedelta(days=12)
    return expect("irb.consent_version_not_approved")


@defect
def irb_continuing_review_missing(b: Bench, _: str) -> list[Expected]:
    b.drop(IrbLetter, lambda f: f.review == IrbReview.CONTINUING_REVIEW)
    return expect("irb.approval_expired")


@defect
def irb_expiring(b: Bench, _: str) -> list[Expected]:
    review_expiry_letter(b).expiration_date = b.world.activation_date + timedelta(days=35)
    return expect("irb.approval_expiring_soon")


@defect
def drop_1572(b: Bench, _: str) -> list[Expected]:
    b.drop(Form1572)
    return expect("form1572.missing")


@defect
def unsign_1572(b: Bench, _: str) -> list[Expected]:
    doc = operative_1572(b)
    form = doc.facts
    form.signature.signed, form.signature.signed_date, form.signature.signer = False, None, None
    path = PurePosixPath(doc.path)
    doc.path = str(path.with_name(f"{path.stem}_FINAL_signed.pdf"))
    return expect("form1572.unsigned")


@defect
def form1572_former_pi(b: Bench, _: str) -> list[Expected]:
    fake = b.world.faker
    former = f"{fake.first_name()} {fake.last_name()}"
    form = operative_1572(b).facts
    form.investigator_name, form.signature.signer = f"{former}, MD", former
    return expect("pi.identity_mismatch")


@defect
def form1572_drop_subi(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    form = operative_1572(b).facts
    form.sub_investigators = [n for n in form.sub_investigators if person_key(n) != person_key(p.name)]
    return expect("form1572.subinvestigator_not_listed", subject(p))


@defect
def form1572_wrong_irb(b: Bench, _: str) -> list[Expected]:
    operative_1572(b).facts.irb.name = f"{b.world.site_name} Institutional Review Board"
    return expect("form1572.irb_mismatch")


@defect
def drop_protocol_sig(b: Bench, _: str) -> list[Expected]:
    version = b.world.current_protocol[0]
    b.drop(ProtocolSignaturePage, lambda f: f.protocol_version == version)
    return expect("protocol.signature_missing")


@defect
def drop_ib(b: Bench, _: str) -> list[Expected]:
    b.drop(InvestigatorBrochure)
    return expect("ib.missing")


# Investigators and staff


@defect
def drop_cv(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.drop(CurriculumVitae, is_person(p))
    return expect("cv.missing", subject(p))


@defect
def unsign_cv(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.one(CurriculumVitae, is_person(p)).signature.signed = False
    b.one(CurriculumVitae, is_person(p)).signature.signed_date = None
    return expect("cv.unsigned", subject(p))


@defect
def stale_cv(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.one(CurriculumVitae, is_person(p)).signature.signed_date = b.world.activation_date - timedelta(days=365 * 2 + 160)
    return expect("cv.stale", subject(p))


@defect
def drop_license(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.drop(MedicalLicense, is_person(p))
    return expect("license.missing", subject(p))


@defect
def license_expired(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.one(MedicalLicense, is_person(p)).expiration_date = b.world.activation_date - timedelta(days=6)
    return expect("license.expired", subject(p))


@defect
def license_expiring(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.one(MedicalLicense, is_person(p)).expiration_date = b.world.activation_date + timedelta(days=40)
    return expect("license.expiring_soon", subject(p))


@defect
def license_expires_on_activation(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.one(MedicalLicense, is_person(p)).expiration_date = b.world.activation_date
    return expect("license.expiring_soon", subject(p))


@defect
def license_wrong_state(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    license = b.one(MedicalLicense, is_person(p))
    license.state = "NJ" if b.world.site_address.state != "NJ" else "NY"
    license.license_number = f"25MA{license.license_number.split('-')[-1]}"
    return expect("license.state_mismatch", subject(p))


@defect
def drop_financial_disclosure(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.drop(FinancialDisclosure, is_person(p))
    return expect("financial_disclosure.missing", subject(p))


@defect
def drop_delegation_log(b: Bench, _: str) -> list[Expected]:
    b.drop(DelegationLog)
    return expect("delegation.log_missing")


def _delegation_row(b: Bench, p: Person) -> DelegationEntry:
    return next(e for e in b.one(DelegationLog).entries if person_key(e.name) == person_key(p.name))


@defect
def delegation_unauthorized(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    row = _delegation_row(b, p)
    row.pi_authorized, row.pi_authorized_on = False, None
    return expect("delegation.pi_authorization_missing", subject(p))


@defect
def drop_gcp(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.drop(GcpCertificate, is_person(p))
    return expect("training.gcp_missing", subject(p))


@defect
def gcp_expired(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    cert = b.one(GcpCertificate, is_person(p))
    cert.expiration_date = b.world.as_of - timedelta(days=50)
    cert.completion_date = cert.expiration_date - timedelta(days=3 * 365)
    return expect("training.gcp_expired", subject(p))


@defect
def gcp_expiring(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    cert = b.one(GcpCertificate, is_person(p))
    cert.expiration_date = b.world.activation_date + timedelta(days=21)
    cert.completion_date = cert.expiration_date - timedelta(days=3 * 365)
    return expect("training.gcp_expiring_soon", subject(p))


def _training_rows(b: Bench, p: Person) -> list[TrainingEntry]:
    return [e for e in b.one(TrainingLog).entries if person_key(e.name) == person_key(p.name)]


@defect
def drop_protocol_training(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    log = b.one(TrainingLog)
    log.entries = [e for e in log.entries if person_key(e.name) != person_key(p.name)]
    return expect("training.protocol_missing", subject(p))


@defect
def training_old_version(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    for row in _training_rows(b, p):
        row.protocol_version = b.world.protocol_versions[0][0]
        row.training_date = b.world.protocol_versions[0][1] + timedelta(days=30)
    return expect("training.protocol_version_outdated", subject(p))


@defect
def training_after_delegation(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    first_training = min(row.training_date for row in _training_rows(b, p))
    row = _delegation_row(b, p)
    row.start_date = row.pi_authorized_on = first_training - timedelta(days=9)
    return expect("training.after_delegation_start", subject(p))


# Laboratories


def _lab_certs(b: Bench, lab: Lab) -> list[LabCertificate]:
    return [d.facts for d in b.all(LabCertificate, lambda f: f.laboratory.name == lab.name)]


@defect
def drop_lab_certificates(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    b.drop(LabCertificate, lambda f: f.laboratory.name == lab.name)
    return expect("lab.certificate_missing", f"lab:{lab_key(lab.name)}")


@defect
def lab_certificate_expired(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    clia = next(c for c in _lab_certs(b, lab) if c.certifier == "CLIA")
    clia.expiration_date = b.world.activation_date - timedelta(days=10)
    clia.effective_date = clia.expiration_date - timedelta(days=729)
    return expect("lab.certificate_expired", f"lab:{lab_key(lab.name)}")


@defect
def lab_certificate_expiring(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    clia = next(c for c in _lab_certs(b, lab) if c.certifier == "CLIA")
    clia.expiration_date = b.world.activation_date + timedelta(days=55)
    clia.effective_date = clia.expiration_date - timedelta(days=729)
    return expect("lab.certificate_expiring_soon", f"lab:{lab_key(lab.name)}")


@defect
def lab_certificate_other_address(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    moved = Address(
        line=f"{int(lab.address.line.split()[0]) + 2200} Industrial Parkway",
        city=lab.address.city,
        state=lab.address.state,
        zip=f"{int(lab.address.zip) + 7:05d}",
    )
    for cert in _lab_certs(b, lab):
        cert.laboratory.address = moved
    return expect("lab.identity_mismatch", f"lab:{lab_key(lab.name)}")


@defect
def drop_normal_ranges(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    b.drop(LabNormalRanges, lambda f: f.laboratory_name == lab.name)
    return expect("lab.normal_ranges_missing", f"lab:{lab_key(lab.name)}")


# Equipment


def _calibration(b: Bench, target: str) -> EquipmentCalibration:
    asset = b.asset(target)
    return b.one(EquipmentCalibration, lambda f: f.asset_id == asset.asset_id)


@defect
def drop_calibration(b: Bench, target: str) -> list[Expected]:
    asset = b.asset(target)
    b.drop(EquipmentCalibration, lambda f: f.asset_id == asset.asset_id)
    return expect("equipment.calibration_missing", f"equipment:{asset.kind}")


@defect
def calibration_overdue(b: Bench, target: str) -> list[Expected]:
    cal = _calibration(b, target)
    cal.next_due_date = b.world.activation_date - timedelta(days=12)
    cal.calibration_date = cal.next_due_date - timedelta(days=365)
    return expect("equipment.calibration_overdue", f"equipment:{cal.asset_id}")


@defect
def calibration_due_soon(b: Bench, target: str) -> list[Expected]:
    cal = _calibration(b, target)
    cal.next_due_date = b.world.activation_date + timedelta(days=25)
    cal.calibration_date = cal.next_due_date - timedelta(days=365)
    return expect("equipment.calibration_due_soon", f"equipment:{cal.asset_id}")


@defect
def calibration_wrong_asset(b: Bench, target: str) -> list[Expected]:
    cal = _calibration(b, target)
    prefix, number = cal.asset_id.split("-")
    cal.asset_id = f"{prefix}-{(int(number) + 317) % 900 + 100}"
    return expect("equipment.id_mismatch", f"equipment:{cal.asset_id}")


@defect
def consent_amendment_not_approved(b: Bench, _: str) -> list[Expected]:
    letter = irb_letter(b, IrbReview.AMENDMENT).facts
    letter.approved_consent_versions = [b.world.consent_versions[0][0]]
    current(b, ConsentForm).irb_approval_stamp_date = None
    return expect("irb.consent_version_not_approved")


@defect
def gcp_implicit_expired(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    cert = b.one(GcpCertificate, is_person(p))
    cert.provider, cert.course = "NIDA Clinical Trials Network", "Good Clinical Practice"
    cert.expiration_date = None
    cert.completion_date = b.world.activation_date - timedelta(days=3 * 365 + 20)
    return expect("training.gcp_expired", subject(p))


@defect
def form1572_drop_lab(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    form = operative_1572(b).facts
    form.laboratories = [site for site in form.laboratories if site.name != lab.name]
    return expect("form1572.lab_not_listed", f"lab:{lab_key(lab.name)}")


@defect
def task_outside_role(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    row = _delegation_row(b, p)
    row.tasks = sorted({*row.tasks, "E"})
    return expect("delegation.task_outside_role", subject(p))


@defect
def delegation_authorized_late(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    row = _delegation_row(b, p)
    row.pi_authorized_on = min(row.start_date + timedelta(days=6), b.world.as_of)
    return expect("delegation.authorized_after_start", subject(p))


# Cascades: one event that leaves several linked gaps


@defect
def staff_turnover(b: Bench, _: str) -> list[Expected]:
    """A sub-investigator joins after the 1572 was signed; the paperwork only partly follows."""
    w, fake = b.world, b.world.faker
    joined = w.as_of - timedelta(days=6)
    p = Person(
        first=fake.first_name(),
        middle=fake.first_name(),
        last=fake.last_name(),
        role=Role.SUB_INVESTIGATOR,
        license_number=f"{w.site_address.state}-{fake.random_int(100000, 999999)}",
        license_expires=w.activation_date + timedelta(days=400),
        gcp_completed=w.as_of - timedelta(days=200),
        cv_signed=joined - timedelta(days=3),
        delegation_start=joined,
    )
    names = {"first": p.first, "last": p.last}
    b.docs += [
        Document(
            path=b.path("cv", **names),
            facts=CurriculumVitae(
                person_name=f"{p.first} {p.middle[0]}. {p.last}",
                degrees=["MD"],
                current_position="Sub Investigator",
                signature=Signature(signed=True, signer=p.name, signed_date=p.cv_signed),
            ),
        ),
        Document(
            path=b.path("license", **names),
            facts=MedicalLicense(
                person_name=p.formal,
                license_number=p.license_number,
                state=w.site_address.state,
                status="Active",
                issue_date=p.license_expires - timedelta(days=365 * 12),
                expiration_date=p.license_expires,
            ),
        ),
        Document(
            path=b.path("gcp", **names),
            facts=GcpCertificate(
                person_name=p.name,
                course="Good Clinical Practice (ICH E6) - Basic",
                provider="CITI Program",
                completion_date=p.gcp_completed,
                expiration_date=p.gcp_completed + timedelta(days=3 * 365),
            ),
        ),
    ]
    b.one(DelegationLog).entries.append(
        DelegationEntry(
            name=p.formal,
            role=Role.SUB_INVESTIGATOR,
            tasks=ROLE_TASKS[Role.SUB_INVESTIGATOR],
            start_date=joined,
            staff_signed=True,
            pi_authorized=True,
            pi_authorized_on=w.as_of - timedelta(days=1),
        )
    )
    signed_doc = operative_1572(b)
    draft = signed_doc.facts.model_copy(deep=True)
    draft.sub_investigators.append(p.formal)
    draft.signature = Signature(signed=False)
    stem = PurePosixPath(signed_doc.path)
    b.docs.append(Document(path=str(stem.with_name(f"{stem.stem}_revised_for_signature.pdf")), facts=draft))
    who = f"person:{person_key(p.name)}"
    return [
        Expected(check=check, subject=who)
        for check in [
            "form1572.subinvestigator_not_listed",
            "financial_disclosure.missing",
            "delegation.authorized_after_start",
            "training.protocol_missing",
        ]
    ]


@defect
def amendment_pending(b: Bench, _: str) -> list[Expected]:
    """The sponsor issued a new amendment; the site trained on it before the IRB approved it."""
    w = b.world
    issued = w.as_of - timedelta(days=24)
    protocol_doc = max(b.all(Protocol), key=lambda d: version_key(d.facts.version))
    protocol = protocol_doc.facts.model_copy(update={"version": "3.0", "version_date": issued})
    consent_doc = max(b.all(ConsentForm), key=lambda d: version_key(d.facts.version))
    consent = consent_doc.facts.model_copy(
        update={"version": "3.0", "version_date": issued + timedelta(days=3), "irb_approval_stamp_date": None}
    )
    receipt = irb_letter(b, IrbReview.AMENDMENT).facts.model_copy(
        deep=True,
        update={
            "determination": IrbDetermination.SUBMISSION_ACKNOWLEDGED,
            "letter_date": w.as_of - timedelta(days=12),
            "approval_date": None,
            "expiration_date": None,
            "approved_protocol_version": None,
            "approved_consent_versions": [],
        },
    )
    receipt.signature = Signature(signed=True, signer="IRB Analyst", signed_date=receipt.letter_date)
    b.docs += [
        Document(path=b.path("protocol", protocol=w.protocol_number, version="3.0"), facts=protocol),
        Document(path=b.path("icf", version="3.0"), facts=consent),
        Document(
            path=b.path("irb", irb_doc="Amendment_2_Submission", day=receipt.letter_date.isoformat()),
            facts=receipt,
        ),
    ]
    b.one(TrainingLog).entries += [
        TrainingEntry(name=p.name, protocol_version="3.0", training_date=w.as_of - timedelta(days=4)) for p in w.people
    ]
    return (
        expect("irb.protocol_version_not_approved")
        + expect("irb.consent_version_not_approved")
        + expect("protocol.signature_missing")
    )


# Traps: benign variation that must not produce findings


@trap
def name_variants(b: Bench, target: str) -> None:
    p = b.person(target)
    b.one(MedicalLicense, is_person(p)).person_name = f"{p.last.upper()}, {p.first.upper()} {p.middle[0]}"
    b.one(CurriculumVitae, is_person(p)).person_name = f"{p.first} {p.middle} {p.last}, MD, PhD"
    if p.role == Role.PRINCIPAL_INVESTIGATOR:
        for letter in b.all(IrbLetter):
            letter.facts.investigator_name = f"Dr. {p.first} {p.last}"


@trap
def lab_alias(b: Bench, target: str) -> None:
    lab = b.lab(target)
    for cert in _lab_certs(b, lab):
        cert.laboratory.name = f"{lab.name}, Inc."
    b.one(LabNormalRanges, lambda f: f.laboratory_name == lab.name).laboratory_name = lab.name.replace(
        "Laboratories", "Labs"
    ).replace("Laboratory", "Lab")


@trap
def unlisted_staff_documents(b: Bench, _: str) -> None:
    fake, w = b.world.faker, b.world
    first, last = fake.first_name(), fake.last_name()
    signed = b.all(CurriculumVitae)[0].facts.signature.model_copy(update={"signer": f"{first} {last}"})
    cv = CurriculumVitae(
        person_name=f"{first} {last}", degrees=["BS"], current_position="Research Assistant", signature=signed
    )
    gcp = GcpCertificate(
        person_name=f"{first} {last}",
        course="Good Clinical Practice (ICH E6) - Basic",
        provider="CITI Program",
        completion_date=w.as_of - timedelta(days=4 * 365),
        expiration_date=w.as_of - timedelta(days=365),
    )
    folder = PurePosixPath(b.all(CurriculumVitae)[0].path).parent
    b.docs.append(Document(path=str(folder / f"{last}_{first}_CV_archive.pdf"), facts=cv))
    b.docs.append(Document(path=str(folder / f"{last}_{first}_GCP_2022.pdf"), facts=gcp))


@trap
def departed_staff(b: Bench, target: str) -> None:
    p = b.person(target)
    row = _delegation_row(b, p)
    row.end_date = row.start_date + timedelta(days=1)
    b.drop(GcpCertificate, is_person(p))


@trap
def gcp_without_expiry(b: Bench, target: str) -> None:
    p = b.person(target)
    cert = b.one(GcpCertificate, is_person(p))
    cert.expiration_date, cert.provider = None, "NIDA Clinical Trials Network"
    cert.completion_date = b.world.activation_date - timedelta(days=30 * 30)


@trap
def misleading_1572_filename(b: Bench, _: str) -> None:
    doc = operative_1572(b)
    path = PurePosixPath(doc.path)
    doc.path = str(path.with_name(f"{path.stem}_DRAFT_v2.pdf"))


@trap
def unsigned_1572_copy(b: Bench, _: str) -> None:
    signed_doc = operative_1572(b)
    copy = signed_doc.facts.model_copy(deep=True)
    copy.signature = Signature(signed=False)
    stem = PurePosixPath(signed_doc.path)
    b.docs.append(Document(path=str(stem.with_name(f"{stem.stem}_blank_template.pdf")), facts=copy))
