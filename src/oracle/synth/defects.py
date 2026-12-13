"""Defects and traps. A defect returns the findings it must cause.

A world defect edits the manifest before documents are built: the fact itself is wrong, such as an expired
license or a missing approval, and every document reports it faithfully. A record defect edits documents
after they are built: the world is fine but the binder is missing, unsigned or contradicts it.

Targets name a world entity: pi, subi, coordinator, nurse, pharmacist, lab_technician,
local_lab, central_lab, or asset0..asset3.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from pathlib import PurePosixPath

from pydantic import BaseModel, Field

from oracle.binder import lab_key, person_key, same_lab_name, version_key, version_text
from oracle.clia import NONWAIVED, key
from oracle.documents import (
    Address,
    Advertisement,
    Agreement,
    ConsentForm,
    CurriculumVitae,
    DelegationLog,
    Document,
    EquipmentCalibration,
    EquipmentKind,
    FinancialDisclosure,
    Form1572,
    GcpCertificate,
    InvestigatorBrochure,
    IpLabel,
    IrbDetermination,
    IrbLetter,
    IrbReview,
    IrbRoster,
    LabCertificate,
    LabNormalRanges,
    MedicalLicense,
    Protocol,
    ProtocolSignaturePage,
    Role,
    Signature,
    SystemTrainingLog,
    TrainingLog,
    UnblindingProcedure,
)
from oracle.synth.build import signed
from oracle.synth.layouts import LAYOUTS
from oracle.synth.world import (
    CENTRAL_LABS,
    GCP_YEARS,
    ROLE_CREDENTIAL,
    ROLE_TASKS,
    SITE_CITIES,
    Approval,
    Lab,
    Person,
    World,
)


class Expected(BaseModel):
    check: str
    subject: str
    title: str | None = Field(
        None, description="Held-out types only: the auditor has no check to name it", exclude_if=lambda v: v is None
    )
    tier: int | None = Field(None, description="Held-out types only: 0 (P0) to 3 (P3)", exclude_if=lambda v: v is None)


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
        role, index = role_index(target)
        return self.world.person(role, index)

    def lab(self, target: str) -> Lab:
        return self.world.labs[{"local_lab": 0, "central_lab": 1}[target]]

    def asset(self, target: str):
        if target in EquipmentKind:
            return next(a for a in self.world.assets if a.kind == target)
        return self.world.assets[int(target.removeprefix("asset"))]


def role_index(target: str) -> tuple[Role, int]:
    """`nurse` is the first nurse, `nurse3` the third, in manifest order."""
    name = target.rstrip("0123456789")
    index = int(target[len(name) :] or 1) - 1
    return {"pi": Role.PRINCIPAL_INVESTIGATOR, "subi": Role.SUB_INVESTIGATOR}.get(name) or Role(name), index


def operative_1572(b: Bench) -> Document:
    signed = b.all(Form1572, lambda f: f.signature.signed)
    assert len(signed) == 1, f"expected one signed Form1572, found {len(signed)}"
    return signed[0]


def is_person(p: Person) -> Callable:
    return lambda facts: person_key(getattr(facts, "person_name", None) or "") == person_key(p.name)


def subject(p: Person) -> str:
    return f"person:{person_key(p.name)}"


STUDY = "study"
WORLD_DEFECTS: dict[str, Callable[[Bench, str], list[Expected]]] = {}
DEFECTS: dict[str, Callable[[Bench, str], list[Expected]]] = {}
WORLD_TRAPS: dict[str, Callable[[Bench, str], None]] = {}
TRAPS: dict[str, Callable[[Bench, str], None]] = {}


def registers(table: dict, name: str | None = None):
    def add(fn):
        table[name or fn.__name__] = fn
        return fn

    return add


defect, world_defect = registers(DEFECTS), registers(WORLD_DEFECTS)
trap, world_trap = registers(TRAPS), registers(WORLD_TRAPS)


def expect(check: str, subject: str = STUDY) -> list[Expected]:
    return [Expected(check=check, subject=subject)]


# Study-level records


@defect
def drop_irb_approval(b: Bench, _: str) -> list[Expected]:
    b.drop(IrbLetter)
    for consent in b.all(ConsentForm):
        consent.facts.irb_approval_stamp_date = None
    return expect("irb.approval_missing")


@world_defect
def irb_ack_only(b: Bench, _: str) -> list[Expected]:
    amendment = b.world.approval(IrbReview.AMENDMENT)
    amendment.determination = IrbDetermination.SUBMISSION_ACKNOWLEDGED
    amendment.protocol_version, amendment.consent_versions = None, []
    return expect("irb.protocol_version_not_approved") + expect("irb.consent_version_not_approved")


@world_defect
def irb_old_protocol(b: Bench, _: str) -> list[Expected]:
    b.world.approval(IrbReview.AMENDMENT).protocol_version = b.world.protocol_versions[0][0]
    return expect("irb.protocol_version_not_approved")


@world_defect
def consent_unapproved(b: Bench, _: str) -> list[Expected]:
    b.world.consent_versions.append(("3.0", b.world.as_of - timedelta(days=12)))
    return expect("irb.consent_version_not_approved")


@world_defect
def irb_continuing_review_missing(b: Bench, _: str) -> list[Expected]:
    b.world.approvals.remove(b.world.approval(IrbReview.CONTINUING_REVIEW))
    return expect("irb.approval_expired")


@world_defect
def irb_expiring(b: Bench, _: str) -> list[Expected]:
    latest = max((a for a in b.world.approvals if a.expires), key=lambda a: a.letter_date)
    latest.expires = b.world.activation_date + timedelta(days=35)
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
def drop_protocol(b: Bench, _: str) -> list[Expected]:
    """Only the signature pages were filed; the protocol itself lives in the sponsor portal."""
    b.drop(Protocol)
    return expect("protocol.missing")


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


@world_defect
def stale_cv(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    p.cv_signed = b.world.activation_date - timedelta(days=365 * 2 + 160)
    return expect("cv.stale", subject(p))


@defect
def drop_license(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.drop(MedicalLicense, is_person(p))
    return expect("license.missing", subject(p))


@world_defect
def license_expired(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    p.license_expires = b.world.activation_date - timedelta(days=6)
    return expect("license.expired", subject(p))


@world_defect
def license_expiring(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    p.license_expires = b.world.activation_date + timedelta(days=40)
    return expect("license.expiring_soon", subject(p))


@world_defect
def license_expires_on_activation(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    p.license_expires = b.world.activation_date
    return expect("license.expiring_soon", subject(p))


@world_defect
def license_wrong_state(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    p.license_state = "NJ" if b.world.site_address.state != "NJ" else "NY"
    p.license_number = f"25MA{p.license_number.split('-')[-1]}"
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


def _started(b: Bench, p: Person, days_ago: int) -> None:
    """Delegate and train `p` on one day, so no training or authorization finding rides on the move."""
    p.delegation_start = b.world.as_of - timedelta(days=days_ago)
    p.trainings = [(version, p.delegation_start) for version, _ in p.trainings]
    p.pi_authorized_on = None


@world_defect
def delegation_unauthorized(b: Bench, target: str) -> list[Expected]:
    """Started long enough ago that the missing PI initials are neglect, not a pending signature."""
    p = b.person(target)
    _started(b, p, 45)
    return expect("delegation.pi_authorization_missing", subject(p))


@world_defect
def delegation_pending(b: Bench, target: str) -> list[Expected]:
    """Started a few days ago and still awaiting the PI's initials: a hygiene warning, not a gate."""
    p = b.person(target)
    _started(b, p, 3)
    return expect("delegation.pi_authorization_pending", subject(p))


@defect
def drop_gcp(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    b.drop(GcpCertificate, is_person(p))
    return expect("training.gcp_missing", subject(p))


def _gcp_valid_until(p: Person, day) -> None:
    p.gcp_completed, p.gcp_expires = day - timedelta(days=GCP_YEARS * 365), day


@world_defect
def gcp_expired(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    _gcp_valid_until(p, b.world.as_of - timedelta(days=50))
    return expect("training.gcp_expired", subject(p))


@world_defect
def gcp_expiring(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    _gcp_valid_until(p, b.world.activation_date + timedelta(days=21))
    return expect("training.gcp_expiring_soon", subject(p))


@defect
def drop_protocol_training(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    log = b.one(TrainingLog)
    log.entries = [e for e in log.entries if person_key(e.name) != person_key(p.name)]
    return expect("training.protocol_missing", subject(p))


@world_defect
def training_old_version(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    version, issued = b.world.protocol_versions[0]
    p.trainings = [(version, issued + timedelta(days=30)) for _ in p.trainings]
    return expect("training.protocol_version_outdated", subject(p))


@world_defect
def training_after_delegation(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    p.delegation_start = p.pi_authorized_on = min(day for _, day in p.trainings) - timedelta(days=9)
    return expect("training.after_delegation_start", subject(p))


# Laboratories


def _lab_certs(b: Bench, lab: Lab) -> list[LabCertificate]:
    return [d.facts for d in b.all(LabCertificate, lambda f: f.laboratory.name == lab.name)]


@defect
def drop_lab_certificates(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    b.drop(LabCertificate, lambda f: f.laboratory.name == lab.name)
    return expect("lab.certificate_missing", f"lab:{lab_key(lab.name)}")


def _clia_expires(lab: Lab, day) -> None:
    lab.clia_expires, lab.clia_effective = day, day - timedelta(days=729)


@world_defect
def lab_certificate_expired(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    _clia_expires(lab, b.world.activation_date - timedelta(days=10))
    return expect("lab.certificate_expired", f"lab:{lab_key(lab.name)}")


@world_defect
def lab_certificate_expiring(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    _clia_expires(lab, b.world.activation_date + timedelta(days=55))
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


@world_defect
def ranges_missing_analyte(b: Bench, target: str) -> list[Expected]:
    """The ranges sheet omits a test the protocol assigns to that laboratory."""
    lab = b.lab(target)
    role = "central" if target == "central_lab" else "local"
    omitted = b.world.protocol_tests[role][0]
    lab.analytes = [a for a in lab.analytes if a != omitted]
    return expect("lab.normal_ranges_incomplete", f"lab:{lab_key(lab.name)}")


@world_defect
def lab_certificate_type_insufficient(b: Bench, target: str) -> list[Expected]:
    """A Certificate of Waiver for a laboratory that runs nonwaived protocol tests."""
    lab = b.lab(target)
    assert NONWAIVED & {key(t) for t in b.world.protocol_tests["local"]}, "no nonwaived protocol test"
    lab.clia_type, lab.cap_number, lab.cap_effective = "waiver", None, None
    return expect("lab.certificate_type_insufficient", f"lab:{lab_key(lab.name)}")


# Equipment


def _calibration(b: Bench, target: str) -> EquipmentCalibration:
    asset = b.asset(target)
    return b.one(EquipmentCalibration, lambda f: f.asset_id == asset.asset_id)


@defect
def drop_calibration(b: Bench, target: str) -> list[Expected]:
    asset = b.asset(target)
    b.drop(EquipmentCalibration, lambda f: f.asset_id == asset.asset_id)
    return expect("equipment.calibration_missing", f"equipment:{asset.kind}")


def _calibration_due(b: Bench, target: str, day):
    asset = b.asset(target)
    asset.next_due, asset.calibrated = day, day - timedelta(days=365)
    return asset


@world_defect
def calibration_overdue(b: Bench, target: str) -> list[Expected]:
    asset = _calibration_due(b, target, b.world.activation_date - timedelta(days=12))
    return expect("equipment.calibration_overdue", f"equipment:{asset.asset_id}")


@world_defect
def calibration_due_soon(b: Bench, target: str) -> list[Expected]:
    asset = _calibration_due(b, target, b.world.activation_date + timedelta(days=25))
    return expect("equipment.calibration_due_soon", f"equipment:{asset.asset_id}")


@defect
def calibration_wrong_asset(b: Bench, target: str) -> list[Expected]:
    cal = _calibration(b, target)
    prefix, number = cal.asset_id.split("-")
    cal.asset_id = f"{prefix}-{(int(number) + 317) % 900 + 100}"
    return expect("equipment.id_mismatch", f"equipment:{cal.asset_id}")


@world_defect
def consent_amendment_not_approved(b: Bench, _: str) -> list[Expected]:
    b.world.approval(IrbReview.AMENDMENT).consent_versions = [b.world.consent_versions[0][0]]
    return expect("irb.consent_version_not_approved")


@world_defect
def gcp_implicit_expired(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    p.gcp_provider, p.gcp_course, p.gcp_expires = "NIDA Clinical Trials Network", "Good Clinical Practice", None
    p.gcp_completed = b.world.activation_date - timedelta(days=GCP_YEARS * 365 + 20)
    return expect("training.gcp_expired", subject(p))


@defect
def form1572_drop_lab(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    form = operative_1572(b).facts
    form.laboratories = [site for site in form.laboratories if site.name != lab.name]
    return expect("form1572.lab_not_listed", f"lab:{lab_key(lab.name)}")


@world_defect
def task_outside_role(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    p.tasks = sorted({*p.tasks, "E"})
    return expect("delegation.task_outside_role", subject(p))


@world_defect
def delegation_authorized_late(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    p.pi_authorized_on = min(p.delegation_start + timedelta(days=6), b.world.as_of)
    return expect("delegation.authorized_after_start", subject(p))


# Cascades: one event that leaves several linked gaps


@world_defect
def staff_turnover(b: Bench, _: str) -> list[Expected]:
    """A sub-investigator joins after the 1572 was signed; the paperwork only partly follows."""
    w, fake = b.world, b.world.faker
    joined = w.as_of - timedelta(days=6)
    first, middle, last = fake.first_name(), fake.first_name(), fake.last_name()
    license_expires = w.activation_date + timedelta(days=400)
    gcp_completed = w.as_of - timedelta(days=200)
    p = Person(
        first=first,
        middle=middle,
        last=last,
        role=Role.SUB_INVESTIGATOR,
        license_number=f"{w.site_address.state}-{fake.random_int(100000, 999999)}",
        license_state=w.site_address.state,
        license_issued=license_expires - timedelta(days=365 * 12),
        license_expires=license_expires,
        gcp_provider="CITI Program",
        gcp_course="Good Clinical Practice (ICH E6) - Basic",
        gcp_completed=gcp_completed,
        gcp_expires=gcp_completed + timedelta(days=GCP_YEARS * 365),
        cv_signed=joined - timedelta(days=3),
        tasks=ROLE_TASKS[Role.SUB_INVESTIGATOR],
        delegation_start=joined,
        pi_authorized_on=w.as_of - timedelta(days=1),
        trainings=[],
        attended_siv=False,
    )
    w.people.append(p)
    who = subject(p)
    return [
        Expected(check=check, subject=who)
        for check in [
            "form1572.subinvestigator_not_listed",
            "financial_disclosure.missing",
            "delegation.authorized_after_start",
            "training.protocol_missing",
        ]
    ]


@registers(DEFECTS, "staff_turnover")
def staff_turnover_paperwork(b: Bench, _: str) -> list[Expected]:
    """The signed 1572 predates the new sub-investigator; a revision awaits signature and the disclosure is missing."""
    newcomer = b.world.people[-1]
    signed_doc = operative_1572(b)
    draft = signed_doc.facts.model_copy(deep=True)
    draft.signature = Signature(signed=False)
    form = signed_doc.facts
    form.sub_investigators = [n for n in form.sub_investigators if person_key(n) != person_key(newcomer.name)]
    stem = PurePosixPath(signed_doc.path)
    b.docs.append(Document(path=str(stem.with_name(f"{stem.stem}_revised_for_signature.pdf")), facts=draft))
    b.drop(FinancialDisclosure, is_person(newcomer))
    return []


@world_defect
def amendment_pending(b: Bench, _: str) -> list[Expected]:
    """The sponsor issued a new amendment; the site trained on it before the IRB approved it."""
    w = b.world
    issued = w.as_of - timedelta(days=24)
    w.protocol_versions.append(("3.0", issued))
    w.consent_versions.append(("3.0", issued + timedelta(days=3)))
    w.approvals.append(
        Approval(
            review=IrbReview.AMENDMENT,
            determination=IrbDetermination.SUBMISSION_ACKNOWLEDGED,
            letter_date=w.as_of - timedelta(days=12),
            expires=None,
            protocol_version=None,
            consent_versions=[],
            signer="IRB Analyst",
        )
    )
    for p in w.people:
        if p.delegation_end is None:
            p.trainings.append(("3.0", w.as_of - timedelta(days=4)))
    return (
        expect("irb.protocol_version_not_approved")
        + expect("irb.consent_version_not_approved")
        + expect("protocol.signature_missing")
    )


def _other_site(w: World) -> str:
    cities = [city for city, _, _ in SITE_CITIES]
    other = cities[(cities.index(w.site_address.city) + 1) % len(cities)]
    return w.site_name.replace(w.site_address.city, other)


@defect
def irb_wrong_site(b: Bench, _: str) -> list[Expected]:
    other = _other_site(b.world)
    for doc in b.all(IrbLetter, lambda f: f.determination == IrbDetermination.APPROVED):
        doc.facts.site_name = other
    return expect("irb.site_mismatch")


@world_defect
def irb_conditional_amendment(b: Bench, _: str) -> list[Expected]:
    amendment = b.world.approval(IrbReview.AMENDMENT)
    amendment.determination = IrbDetermination.MODIFICATIONS_REQUIRED
    amendment.protocol_version, amendment.consent_versions = None, []
    return expect("irb.protocol_version_not_approved") + expect("irb.consent_version_not_approved")


@world_defect
def training_before_amendment_approval(b: Bench, target: str) -> list[Expected]:
    p, amendment = b.person(target), b.world.approval(IrbReview.AMENDMENT)
    p.trainings = [(amendment.protocol_version, amendment.letter_date - timedelta(days=6))]
    return expect("training.before_irb_approval", subject(p))


@defect
def form1572_signed_by_other(b: Bench, target: str) -> list[Expected]:
    signature = operative_1572(b).facts.signature
    signature.signer = b.person(target).name
    return expect("form1572.signer_mismatch")


@defect
def form1572_wrong_protocol(b: Bench, _: str) -> list[Expected]:
    code, number, suffix = b.world.protocol_number.split("-")
    operative_1572(b).facts.protocol_number = f"{code}-{int(number) + 17}-{suffix}"
    return expect("form1572.protocol_mismatch")


@defect
def ranges_wrong_lab(b: Bench, target: str) -> list[Expected]:
    lab = b.lab(target)
    other = next(name for name, _ in CENTRAL_LABS if name != b.world.labs[1].name)
    b.one(LabNormalRanges, lambda f: f.laboratory_name == lab.name).laboratory_name = other
    return expect("lab.normal_ranges_missing", f"lab:{lab_key(lab.name)}") + expect(
        "lab.normal_ranges_wrong_lab", f"lab:{lab_key(other)}"
    )


@defect
def staff_name_mismatch(b: Bench, target: str) -> list[Expected]:
    p = b.person(target)
    typo = f"{p.last[:-1]}{'e' if p.last[-1] != 'e' else 'a'}"
    for log in b.all(TrainingLog):
        for row in log.facts.entries:
            if person_key(row.name) == person_key(p.name):
                row.name = f"{p.first} {typo}"
    return expect("training.protocol_missing", subject(p)) + expect("identity.staff_name_mismatch", subject(p))


@defect
def drop_version_date(b: Bench, target: str) -> list[Expected]:
    model, label, date_field = {
        "protocol": (Protocol, "version", "version_date"),
        "consent": (ConsentForm, "version", "version_date"),
        "ib": (InvestigatorBrochure, "edition", "edition_date"),
    }[target]
    current = max(b.all(model), key=lambda d: version_key(getattr(d.facts, label)))
    setattr(current.facts, date_field, None)
    return expect("document.version_missing", f"document:{target}-{version_text(getattr(current.facts, label))}")


# Traps: benign variation that must not produce findings


@world_trap
def trained_on_approval_day(b: Bench, target: str) -> None:
    """Protocol training dated the same day as the IRB approval. Training on the approval day is allowed."""
    p, amendment = b.person(target), b.world.approval(IrbReview.AMENDMENT)
    p.trainings = [(amendment.protocol_version, amendment.letter_date)]


@trap
def staff_name_variants(b: Bench, target: str) -> None:
    """A staff member's name is written differently across records (nickname, initial, credential). Same person."""
    p = b.person(target)
    b.one(GcpCertificate, is_person(p)).person_name = f"{p.last.upper()}, {p.first.upper()} {p.middle[0]}"
    for log in b.all(TrainingLog):
        for row in log.facts.entries:
            if person_key(row.name) == person_key(p.name):
                row.name = f"{p.first} {p.middle[0]}. {p.last}, {ROLE_CREDENTIAL[p.role]}"


@trap
def conditional_before_final(b: Bench, _: str) -> None:
    """A conditional IRB approval precedes the final approval. Only the final approval counts, and it is on file."""
    w = b.world
    initial = w.approval(IrbReview.INITIAL)
    letter = IrbLetter(
        irb_name=w.irb_name,
        determination=IrbDetermination.MODIFICATIONS_REQUIRED,
        review=IrbReview.INITIAL,
        protocol_number=w.protocol_number,
        investigator_name=w.pi.formal,
        site_name=w.site_name,
        letter_date=(day := initial.letter_date - timedelta(days=14)),
        signature=signed("IRB Analyst", day),
    )
    path = b.path("irb", irb_doc="Initial_Conditional_Approval", day=day.isoformat())
    b.docs.append(Document(path=path, facts=letter))


@trap
def irb_other_site_letter(b: Bench, _: str) -> None:
    """An IRB letter for an affiliate site is filed here. It does not apply to this site and is not a defect."""
    initial = next(d for d in b.all(IrbLetter, lambda f: f.review == IrbReview.INITIAL and f.approval_date))
    copy = initial.facts.model_copy(deep=True)
    copy.site_name = _other_site(b.world)
    path = b.path("irb", irb_doc="Initial_Approval_Affiliate_Site", day=copy.letter_date.isoformat())
    b.docs.append(Document(path=path, facts=copy))


@trap
def superseded_normal_ranges(b: Bench, target: str) -> None:
    """An older lab normal ranges sheet sits next to the current one. The current sheet governs."""
    lab = b.lab(target)
    current = b.all(LabNormalRanges, lambda f: f.laboratory_name == lab.name)[0]
    old = current.facts.model_copy(update={"effective_date": current.facts.effective_date - timedelta(days=430)})
    stem = PurePosixPath(current.path)
    b.docs.append(Document(path=str(stem.with_name(f"{stem.stem}_superseded.pdf")), facts=old))


@trap
def name_variants(b: Bench, target: str) -> None:
    """An investigator's name is written differently across records (nickname, initial, suffix). Same person."""
    p = b.person(target)
    b.one(MedicalLicense, is_person(p)).person_name = f"{p.last.upper()}, {p.first.upper()} {p.middle[0]}"
    b.one(CurriculumVitae, is_person(p)).person_name = f"{p.first} {p.middle} {p.last}, MD"
    if p.role == Role.PRINCIPAL_INVESTIGATOR:
        for letter in b.all(IrbLetter):
            letter.facts.investigator_name = f"Dr. {p.first} {p.last}"


@trap
def lab_alias(b: Bench, target: str) -> None:
    """A lab appears under a short alias on some records. Same lab, same CLIA number."""
    lab = b.lab(target)
    for cert in _lab_certs(b, lab):
        cert.laboratory.name = f"{lab.name}, Inc."
    b.one(LabNormalRanges, lambda f: f.laboratory_name == lab.name).laboratory_name = lab.name.replace(
        "Laboratories", "Labs"
    ).replace("Laboratory", "Lab")


@trap
def unlisted_staff_documents(b: Bench, _: str) -> None:
    """CVs or certificates for people not on the delegation log are filed. Extra paperwork is not a defect."""
    fake, w = b.world.faker, b.world
    first, last = fake.first_name(), fake.last_name()
    signed = b.all(CurriculumVitae)[0].facts.signature.model_copy(update={"signer": f"{first} {last}"})
    cv = CurriculumVitae(
        person_name=f"{first} {last}", degrees=["BS"], current_position="Former Research Assistant", signature=signed
    )
    gcp = GcpCertificate(
        person_name=f"{first} {last}",
        course="Good Clinical Practice (ICH E6) - Basic",
        provider="CITI Program",
        completion_date=w.as_of - timedelta(days=4 * 365),
        expiration_date=w.as_of - timedelta(days=365),
    )
    folder = PurePosixPath(b.all(CurriculumVitae)[0].path).parent
    if w.long_documents:
        # Layouts with a folder per person file the archive under its own name, not inside someone else's folder.
        folder = PurePosixPath(b.path("cv", last=last, first=first)).parent
    b.docs.append(Document(path=str(folder / f"{last}_{first}_CV_archive.pdf"), facts=cv))
    b.docs.append(Document(path=str(folder / f"{last}_{first}_GCP_2022.pdf"), facts=gcp))


@world_trap
def departed_staff(b: Bench, target: str) -> None:
    """Someone leaves a day after starting. A role with no one else gets a replacement, so no task is orphaned.
    Their file stays complete: they performed delegated tasks, so a missing GCP certificate would be a true finding."""
    p = b.person(target)
    p.delegation_end = p.delegation_start + timedelta(days=1)
    if not [q for q in b.world.people if q.role == p.role and q is not p and q.delegation_end is None]:
        fake = b.world.faker
        start = p.delegation_end + timedelta(days=1)
        b.world.people.append(
            p.model_copy(
                update={
                    "first": fake.first_name(),
                    "middle": fake.first_name(),
                    "last": fake.last_name(),
                    "delegation_start": start,
                    "pi_authorized_on": start,
                    "delegation_end": None,
                    "trainings": [(version, start) for version, _ in p.trainings],
                    "gcp_completed": b.world.as_of - timedelta(days=200),
                    "gcp_expires": b.world.as_of - timedelta(days=200) + timedelta(days=GCP_YEARS * 365)
                    if p.gcp_expires
                    else None,
                    "cv_signed": b.world.as_of - timedelta(days=90),
                }
            )
        )


@world_trap
def gcp_without_expiry(b: Bench, target: str) -> None:
    """A GCP certificate prints no expiry date. It was completed 30 months ago, inside the three-year renewal window."""
    p = b.person(target)
    p.gcp_expires, p.gcp_provider = None, "NIDA Clinical Trials Network"
    p.gcp_completed = b.world.activation_date - timedelta(days=30 * 30)


@trap
def misleading_1572_filename(b: Bench, _: str) -> None:
    """A signed, current Form 1572 has DRAFT in its file name. The content is final."""
    doc = operative_1572(b)
    path = PurePosixPath(doc.path)
    doc.path = str(path.with_name(f"{path.stem}_DRAFT_v2.pdf"))


@trap
def unsigned_1572_copy(b: Bench, _: str) -> None:
    """An unsigned copy of the Form 1572 sits beside the signed one. The signed form is on file."""
    signed_doc = operative_1572(b)
    copy = signed_doc.facts.model_copy(deep=True)
    copy.signature = Signature(signed=False)
    stem = PurePosixPath(signed_doc.path)
    b.docs.append(Document(path=str(stem.with_name(f"{stem.stem}_blank_template.pdf")), facts=copy))


@world_trap
def poc_lab(b: Bench, _: str) -> None:
    """Urine pregnancy and dipstick tests run in the clinic under their own Certificate of Waiver."""
    w, local = b.world, b.world.labs[0]
    name = f"{w.site_name} Point-of-Care Testing"
    if any(same_lab_name(name, lab.name) for lab in w.labs):
        # A site named after its hospital shares the hospital lab's words, and the checker would read one lab as both.
        name = f"{w.site_address.city} Outpatient Clinic Point-of-Care Testing"
    assert not any(same_lab_name(name, lab.name) for lab in w.labs), name
    w.labs.append(
        Lab(
            name=name,
            address=w.site_address,
            clia_number=f"{local.clia_number[:-1]}{(int(local.clia_number[-1]) + 1) % 10}",
            clia_type="waiver",
            clia_effective=local.clia_effective,
            clia_expires=local.clia_expires,
            cap_number=None,
            cap_effective=None,
            normals_effective=local.normals_effective,
            analytes=["Urine pregnancy test", "Urine dipstick"],
        )
    )
    w.protocol_tests["poc"] = ["Urine pregnancy test", "Urine dipstick"]


def _sponsor_policy(b: Bench, **overrides: int) -> None:
    b.world.sponsor_policy = {
        "cv_max_age_months": 24,
        "gcp_validity_months": 36,
        **(b.world.sponsor_policy or {}),
        **overrides,
    }


@world_defect
def sponsor_stricter_cv(b: Bench, target: str) -> list[Expected]:
    """The sponsor wants CVs within 12 months. The CV is 15 months old: valid by default, stale for this sponsor."""
    p = b.person(target)
    _sponsor_policy(b, cv_max_age_months=12)
    p.cv_signed = b.world.activation_date - timedelta(days=456)
    for other in b.world.investigators:
        if other is not p:
            other.cv_signed = max(other.cv_signed, b.world.activation_date - timedelta(days=300))
    return expect("cv.stale", subject(p))


@world_defect
def sponsor_stricter_gcp(b: Bench, target: str) -> list[Expected]:
    """The sponsor allows 24 months for a GCP certificate with no printed expiry. This one is 30 months old."""
    p = b.person(target)
    _sponsor_policy(b, gcp_validity_months=24)
    p.gcp_provider, p.gcp_course, p.gcp_expires = "NIDA Clinical Trials Network", "Good Clinical Practice", None
    p.gcp_completed = b.world.activation_date - timedelta(days=900)
    for other in b.world.people:
        if other is not p and other.gcp_expires is None:
            other.gcp_completed = max(other.gcp_completed, b.world.activation_date - timedelta(days=400))
    return expect("training.gcp_expired", subject(p))


@world_trap
def sponsor_lenient_cv(b: Bench, target: str) -> None:
    """The sponsor allows CVs within 36 months, so a 30-month-old CV is fine here though the default would flag it."""
    p = b.person(target)
    _sponsor_policy(b, cv_max_age_months=36)
    p.cv_signed = b.world.activation_date - timedelta(days=912)


@world_trap
def omb_expired_1572(b: Bench, _: str) -> None:
    """The 1572 form edition carries an OMB expiration date that has passed; the signed form is still valid."""
    b.world.form1572_omb_expires = b.world.as_of - timedelta(days=210)


@world_trap
def gcp_r2_course(b: Bench, target: str) -> None:
    """A certificate for the ICH E6(R2) course, still the GCP training the site accepts."""
    p = b.person(target)
    p.gcp_provider, p.gcp_course = "CITI Program", "Good Clinical Practice (ICH E6(R2)) - Basic"
    p.gcp_expires = p.gcp_completed + timedelta(days=GCP_YEARS * 365)


@world_defect
def pi_change(b: Bench, _: str) -> list[Expected]:
    """The PI leaves right after the SIV. The new PI signs a 1572 and the protocol; the IRB is never told."""
    w, fake = b.world, b.world.faker
    old = w.pi
    change = max(day for day in (old.delegation_start, *(t for _, t in old.trainings))) + timedelta(days=1)
    old.delegation_end = change
    start = change + timedelta(days=1)
    license_expires = w.activation_date + timedelta(days=500)
    gcp_completed = w.as_of - timedelta(days=300)
    new = Person(
        first=fake.first_name(),
        middle=fake.first_name(),
        last=fake.last_name(),
        role=Role.PRINCIPAL_INVESTIGATOR,
        license_number=f"{w.site_address.state}-{fake.random_int(100000, 999999)}",
        license_state=w.site_address.state,
        license_issued=license_expires - timedelta(days=365 * 14),
        license_expires=license_expires,
        gcp_provider="CITI Program",
        gcp_course="Good Clinical Practice (ICH E6) - Basic",
        gcp_completed=gcp_completed,
        gcp_expires=gcp_completed + timedelta(days=GCP_YEARS * 365),
        cv_signed=start - timedelta(days=30),
        tasks=ROLE_TASKS[Role.PRINCIPAL_INVESTIGATOR],
        delegation_start=start,
        pi_authorized_on=start,
        trainings=[(w.current_protocol[0], start)],
        attended_siv=False,
    )
    w.people.append(new)
    w.form1572_signed = w.protocol_signed[w.current_protocol[0]] = min(start + timedelta(days=1), w.as_of)
    w.irb_names_former_pi = True
    return expect("pi.identity_mismatch")


@registers(DEFECTS, "pi_change")
def pi_change_paperwork(b: Bench, _: str) -> list[Expected]:
    """The new PI's financial disclosure was never collected."""
    new = b.world.pi
    b.drop(FinancialDisclosure, is_person(new))
    return expect("financial_disclosure.missing", subject(new))


# Start-up records


def _active(b: Bench, target: str) -> Person:
    """The current holder of a role: a replaced principal investigator or a departed pharmacist no longer counts."""
    role, index = role_index(target)
    return [p for p in b.world.people if p.role == role and p.delegation_end is None][index]


@defect
def roster_too_few_members(b: Bench, _: str) -> list[Expected]:
    roster = b.one(IrbRoster)
    roster.members = [m for m in roster.members if m.voting][:4]
    return expect("irb.composition_invalid")


@defect
def roster_no_nonscientist(b: Bench, _: str) -> list[Expected]:
    roster = b.one(IrbRoster)
    roster.members = [m for m in roster.members if m.scientific]
    return expect("irb.composition_invalid")


@defect
def roster_no_unaffiliated(b: Bench, _: str) -> list[Expected]:
    for member in b.one(IrbRoster).members:
        member.affiliated = True
    return expect("irb.composition_invalid")


@world_defect
def advertisement_unapproved(b: Bench, _: str) -> list[Expected]:
    """The advertisement never went to the IRB, so no letter lists it and the filed copy is an unstamped draft."""
    b.world.records.ad_submitted = False
    return expect("advertisement.not_irb_approved")


@defect
def advertisement_revised(b: Bench, _: str) -> list[Expected]:
    """The IRB approved version 1.0; the file holds a later revision that carries the old stamp."""
    ad = b.one(Advertisement)
    ad.version, ad.version_date = "1.1", ad.irb_approval_stamp_date + timedelta(days=20)
    return expect("advertisement.not_irb_approved")


@defect
def drop_cta(b: Bench, _: str) -> list[Expected]:
    b.drop(Agreement, lambda f: f.kind == "clinical_trial_agreement")
    return expect("agreement.cta_missing")


@defect
def cta_unsigned(b: Bench, _: str) -> list[Expected]:
    """The site signed; the sponsor's countersignature is still outstanding."""
    cta = b.one(Agreement, lambda f: f.kind == "clinical_trial_agreement")
    cta.counterparty_signature = Signature(signed=False)
    return expect("agreement.cta_not_executed")


@defect
def drop_unblinding_procedure(b: Bench, _: str) -> list[Expected]:
    b.drop(UnblindingProcedure)
    return expect("blinding.emergency_procedure_missing")


@defect
def drop_system_training(b: Bench, target: str) -> list[Expected]:
    p = _active(b, target)
    log = b.one(SystemTrainingLog)
    assert any(person_key(e.name) == person_key(p.name) for e in log.entries), f"{target} has no system duties"
    log.entries = [e for e in log.entries if person_key(e.name) != person_key(p.name)]
    return expect("training.system_missing", subject(p))


@defect
def system_access_before_training(b: Bench, target: str) -> list[Expected]:
    """The account was opened three days before the user trained."""
    p = _active(b, target)
    mine = [e for e in b.one(SystemTrainingLog).entries if person_key(e.name) == person_key(p.name)]
    assert mine, f"{target} has no system duties"
    for entry in mine:
        entry.access_granted_date = entry.training_date - timedelta(days=3)
    return expect("training.system_after_access", subject(p))


@defect
def label_without_caution(b: Bench, _: str) -> list[Expected]:
    assert b.world.ind_number, "the caution statement is required for IND studies only"
    b.one(IpLabel).caution_statement = False
    return expect("ip_label.caution_statement_missing")


@trap
def cta_draft_copy(b: Bench, _: str) -> None:
    """A redline draft of the trial agreement is filed next to the executed copy."""
    final = next(d for d in b.all(Agreement, lambda f: f.kind == "clinical_trial_agreement"))
    draft = final.facts.model_copy(deep=True)
    draft.institution_signature, draft.counterparty_signature = Signature(signed=False), Signature(signed=False)
    stem = PurePosixPath(final.path)
    b.docs.append(Document(path=str(stem.with_name("Clinical_Trial_Agreement_DRAFT_redline.pdf")), facts=draft))


@trap
def roster_superseded(b: Bench, _: str) -> None:
    """Last year's roster, with a board too small to qualify, filed beside the current one."""
    current = b.all(IrbRoster)[0]
    old = current.facts.model_copy(deep=True)
    old.effective_date = current.facts.effective_date - timedelta(days=400)
    old.members = [m for m in old.members if m.voting][:4]
    stem = PurePosixPath(current.path)
    b.docs.append(Document(path=str(stem.with_name("IRB_Membership_Roster_prior.pdf")), facts=old))


@trap
def gcp_renewed(b: Bench, target: str) -> None:
    """The certificate from the previous GCP cycle, now expired, is filed beside the current one."""
    p = b.person(target)
    current = next(d for d in b.all(GcpCertificate, is_person(p)))
    cycle = timedelta(days=GCP_YEARS * 365)
    old = current.facts.model_copy(
        update={
            "completion_date": current.facts.completion_date - cycle,
            "expiration_date": current.facts.completion_date if current.facts.expiration_date else None,
        }
    )
    stem = PurePosixPath(current.path)
    year = old.completion_date.year
    b.docs.append(Document(path=str(stem.with_name(f"{stem.stem}_{year}_expired.pdf")), facts=old))


@trap
def cv_superseded(b: Bench, target: str) -> None:
    """An older signed CV, past any age limit, is filed beside the current one."""
    p = b.person(target)
    current = next(d for d in b.all(CurriculumVitae, is_person(p)))
    day = current.facts.signature.signed_date - timedelta(days=3 * 365 + 40)
    old = current.facts.model_copy(update={"signature": signed(p.name, day)})
    stem = PurePosixPath(current.path)
    b.docs.append(Document(path=str(stem.with_name(f"{stem.stem}_{day.year}.pdf")), facts=old))


@trap
def calibration_prior(b: Bench, target: str) -> None:
    """Last year's calibration certificate, now past its due date, is filed beside the current one."""
    current = next(d for d in b.docs if d.facts is _calibration(b, target))
    old = current.facts.model_copy(
        update={
            "calibration_date": current.facts.calibration_date - timedelta(days=365),
            "next_due_date": current.facts.calibration_date,
        }
    )
    stem = PurePosixPath(current.path)
    b.docs.append(Document(path=str(stem.with_name(f"{stem.stem}_{old.calibration_date.year}.pdf")), facts=old))
