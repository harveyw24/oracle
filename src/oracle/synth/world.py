"""The world manifest: the seeded ground truth that every binder document is rendered from.

World-level defects edit the manifest before documents are built. Record-level defects edit documents
afterwards, so a document that disagrees with the manifest is a record problem by construction.
"""

import random
from datetime import date, timedelta

from faker import Faker
from pydantic import BaseModel, ConfigDict, Field, computed_field

from oracle.documents import Address, EquipmentKind, IrbDetermination, IrbMember, IrbReview, Role
from oracle.synth.truth.records import HeldOutRecords

SITE_CITIES = [
    ("Boston", "MA", "02114"),
    ("Philadelphia", "PA", "19104"),
    ("Nashville", "TN", "37232"),
    ("Houston", "TX", "77030"),
    ("Ann Arbor", "MI", "48109"),
    ("Seattle", "WA", "98195"),
    ("Durham", "NC", "27710"),
    ("Columbus", "OH", "43210"),
    ("Denver", "CO", "80045"),
    ("Atlanta", "GA", "30322"),
    ("Rochester", "MN", "55905"),
    ("Baltimore", "MD", "21287"),
]
SITE_NAMES = [
    "{city} Clinical Research Center",
    "{city} Medical Center Research Unit",
    "University Hospital of {city}",
    "{city} Regional Health Clinical Trials Office",
    "St. Anne's Hospital {city}",
    "{city} Oncology Associates",
]
SPONSORS = [
    "Halcyon Therapeutics",
    "Meridian Biopharma",
    "Arbor Lane Pharmaceuticals",
    "Corvane Bio",
    "Sundial Therapeutics",
    "Lumetra Pharma",
    "Kestrel Biosciences",
]
CENTRAL_IRBS = [
    (
        "Northstar Independent Review Board",
        Address(line="1200 Commerce Way, Suite 400", city="Columbia", state="MD", zip="21046"),
    ),
    ("Pinecrest Central IRB", Address(line="85 Research Park Drive", city="Cary", state="NC", zip="27513")),
    (
        "Bayview Human Research Protection Board",
        Address(line="410 Harbor Blvd", city="Oakland", state="CA", zip="94607"),
    ),
]
CENTRAL_LABS = [
    ("Covalent Central Laboratories", Address(line="2400 Ellis Road", city="Durham", state="NC", zip="27703")),
    ("Atlas Clinical Lab Services", Address(line="1 Discovery Parkway", city="Indianapolis", state="IN", zip="46202")),
]
INDICATIONS = [
    ("HTX-301", "moderate-to-severe plaque psoriasis"),
    ("MBP-118", "type 2 diabetes with chronic kidney disease"),
    ("ALP-0427", "relapsed follicular lymphoma"),
    ("CVB-552", "chronic migraine"),
    ("SDL-209", "non-alcoholic steatohepatitis"),
    ("LMP-610", "heart failure with preserved ejection fraction"),
    ("KBS-77", "moderate ulcerative colitis"),
]
ROLE_CREDENTIAL = {
    Role.PRINCIPAL_INVESTIGATOR: "MD",
    Role.SUB_INVESTIGATOR: "MD",
    Role.COORDINATOR: "CCRC",
    Role.NURSE: "RN",
    Role.PHARMACIST: "PharmD",
    Role.LAB_TECHNICIAN: "MLS(ASCP)",
}
ROLE_TASKS = {
    Role.PRINCIPAL_INVESTIGATOR: ["A", "B", "C", "D", "E", "F", "G", "H"],
    Role.SUB_INVESTIGATOR: ["A", "B", "C", "D", "E", "F"],
    Role.COORDINATOR: ["A", "G", "H", "I"],
    Role.NURSE: ["J", "K", "L"],
    Role.PHARMACIST: ["M", "N"],
    Role.LAB_TECHNICIAN: ["K", "O"],
}
EQUIPMENT_DESCRIPTIONS = {
    EquipmentKind.ECG: ("GE MAC 2000 12-lead ECG", "ECG"),
    EquipmentKind.CENTRIFUGE: ("Eppendorf 5810R refrigerated centrifuge", "CFG"),
    EquipmentKind.FREEZER: ("Thermo TSX -80C ultra-low freezer", "FRZ"),
    EquipmentKind.REFRIGERATOR: ("Helmer i.Series pharmacy refrigerator", "RFG"),
    EquipmentKind.SCALE: ("Seca 874 digital patient scale", "SCL"),
    EquipmentKind.BP_MONITOR: ("Welch Allyn Connex vital signs monitor", "BPM"),
    EquipmentKind.INFUSION_PUMP: ("Baxter Sigma Spectrum infusion pump", "INF"),
}
PROCEDURE_EQUIPMENT: dict[str, tuple[EquipmentKind, ...]] = {
    "vital_signs": (EquipmentKind.BP_MONITOR,),
    "ecg": (EquipmentKind.ECG,),
    "pk_processing": (EquipmentKind.CENTRIFUGE,),
    "plasma_storage": (EquipmentKind.CENTRIFUGE, EquipmentKind.FREEZER),
    "ip_refrigerated": (EquipmentKind.REFRIGERATOR,),
    "body_weight": (EquipmentKind.SCALE,),
}
OPTIONAL_PROCEDURES = {
    EquipmentKind.ECG: "ecg",
    EquipmentKind.CENTRIFUGE: "pk_processing",
    EquipmentKind.FREEZER: "plasma_storage",
    EquipmentKind.REFRIGERATOR: "ip_refrigerated",
    EquipmentKind.SCALE: "body_weight",
}
GCP_PROVIDERS = [
    ("CITI Program", "Good Clinical Practice (ICH E6) - Basic", True),
    ("CITI Program", "GCP Refresher Course", True),
    ("NIDA Clinical Trials Network", "Good Clinical Practice", False),
    ("ACRP", "Introduction to ICH GCP E6(R3)", False),
]
CLIA_STATE_CODES = {
    s: i
    for i, s in enumerate(
        "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND "
        "OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(),
        start=1,
    )
}
GCP_YEARS = 3
TRAINING_YEARS = 3
AREA_CODES = {
    "Boston": 617,
    "Philadelphia": 215,
    "Nashville": 615,
    "Houston": 713,
    "Ann Arbor": 734,
    "Seattle": 206,
    "Durham": 919,
    "Columbus": 614,
    "Denver": 303,
    "Atlanta": 404,
    "Rochester": 507,
    "Baltimore": 410,
}
EXPECTED_REACTIONS = (
    "headache, nausea, fatigue, diarrhea, upper respiratory tract infection and transient elevation of liver "
    "transaminases"
)


class Person(BaseModel):
    first: str
    middle: str
    last: str
    role: Role
    license_number: str | None
    license_state: str | None
    license_issued: date | None
    license_expires: date | None
    gcp_provider: str
    gcp_course: str
    gcp_completed: date
    gcp_expires: date | None = Field(description="Printed expiry; None when the provider prints only completion")
    cv_signed: date
    tasks: list[str]
    delegation_start: date
    delegation_end: date | None = None
    pi_authorized_on: date | None
    trainings: list[tuple[str, date]] = Field(description="Protocol version and date of each training session")
    attended_siv: bool = True

    @property
    def name(self) -> str:
        return f"{self.first} {self.last}"

    @computed_field
    @property
    def degree_year(self) -> int:
        """Final degree. Physicians are licensed one to three years after it, others start work after it."""
        career = random.Random(f"{self.name}:career")
        if self.license_issued:
            return self.license_issued.year - career.randint(1, 3)
        return self.cv_signed.year - career.randint(4, 20)

    @computed_field
    @property
    def site_start_year(self) -> int:
        """Year the person took their current site position: after training and no later than the signed CV."""
        training = TRAINING_YEARS if self.is_investigator else 1
        earliest = min(self.degree_year + training, self.cv_signed.year)
        return random.Random(f"{self.name}:site").randint(earliest, self.cv_signed.year)

    @property
    def formal(self) -> str:
        return f"{self.first} {self.middle[0]}. {self.last}, {ROLE_CREDENTIAL[self.role]}"

    @property
    def is_investigator(self) -> bool:
        return self.role in (Role.PRINCIPAL_INVESTIGATOR, Role.SUB_INVESTIGATOR)

    @property
    def initials(self) -> str:
        return f"{self.first[0]}{self.middle[0]}{self.last[0]}".upper()

    def delegated_on(self, day: date) -> bool:
        return self.delegation_start <= day and (self.delegation_end is None or day <= self.delegation_end)


class Lab(BaseModel):
    name: str
    address: Address
    clia_number: str
    clia_type: str = "compliance"
    clia_effective: date
    clia_expires: date
    cap_number: str | None
    cap_effective: date | None
    normals_effective: date
    analytes: list[str]


class Asset(BaseModel):
    asset_id: str
    kind: EquipmentKind
    description: str
    serial: str
    calibrated: date
    next_due: date


class Approval(BaseModel):
    review: IrbReview
    determination: IrbDetermination = IrbDetermination.APPROVED
    letter_date: date
    expires: date | None
    protocol_version: str | None
    consent_versions: list[str]
    signer: str = "IRB Chair"

    @property
    def approved(self) -> bool:
        return self.determination == IrbDetermination.APPROVED


INSURERS = ["Hartwell Specialty Insurance", "Lakeshore Life Sciences Underwriters", "Orchard Mutual Clinical Risk"]
CARRIERS = ["FedEx Priority Overnight", "World Courier", "Marken Clinical Logistics"]
ADVERTISEMENT_MEDIA = ["Flyer", "Web posting", "Radio script"]


class RecordsPlan(BaseModel):
    """Dates and identifiers of the start-up records. Anything that depends on the staff is derived when built."""

    irb_members: list[IrbMember]
    roster_effective: date
    site_selection_visit: date
    site_selection_report: date
    initiation_report: date
    ind_received: date
    ind_letter: date
    ind_may_proceed: date
    service_agreement: date
    cta_executed: date
    budget_date: date
    per_participant_usd: int
    startup_fee_usd: int
    insurer: str
    policy_number: str
    insurance_issued: date
    insurance_start: date
    insurance_end: date
    insurance_limit_usd: int
    ad_medium: str
    ad_version_date: date
    ad_submitted: bool = Field(True, description="The advertisement went to the IRB with the initial submission")
    material_date: date
    crf_date: date
    crf_protocol_version: str
    pharmacy_manual_date: date
    label_date: date
    unblinding_date: date
    system_manual_date: date
    materials_ship_date: date
    ip_ship_date: date
    carrier: str
    lot: str
    lot_expiry: date
    coa_release: date


class World(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    seed: int
    as_of: date
    activation_date: date
    sponsor: str
    product: str
    indication: str
    protocol_number: str
    ind_number: str | None
    phase: str
    protocol_versions: list[tuple[str, date]]
    consent_versions: list[tuple[str, date]]
    ib_edition: tuple[str, date]
    site_name: str
    site_address: Address
    irb_name: str
    irb_address: Address
    approvals: list[Approval]
    protocol_signed: dict[str, date] = Field(description="Date the PI signed each protocol version's signature page")
    form1572_signed: date
    form1572_omb_expires: date = Field(date(2029, 9, 30), description="Form edition expiry printed in the header")
    disclosures_signed: date
    siv_date: date
    people: list[Person]
    labs: list[Lab]
    assets: list[Asset]
    protocol_tests: dict[str, list[str]] = Field(
        description="Tests the protocol requires for eligibility and safety, by lab role: local and central"
    )
    procedures: list[str] = Field(description="Protocol procedures; each implies the equipment in PROCEDURE_EQUIPMENT")
    irb_names_former_pi: bool = Field(
        False, description="IRB letters never learned of a change of principal investigator"
    )
    sponsor_policy: dict[str, int] | None = Field(
        None, description="Documentation parameters the sponsor's requirements document sets, when one is filed"
    )
    correspondence: dict[str, date] = Field(description="Dates of the sponsor and IRB letters filed as correspondence")
    sponsor_contacts: dict[str, str] = Field(description="Sponsor staff named in correspondence, by role")
    date_style: str
    planned_enrollment: int
    study_phone: str
    records: RecordsPlan | None = Field(None, exclude_if=lambda value: value is None)
    long_documents: bool = Field(
        False,
        description="Protocols carry the full appendices and CVs the full career",
        exclude_if=lambda value: not value,
    )
    held_out: HeldOutRecords | None = Field(
        None, description="Records only held-out issue types read (dataset v3)", exclude_if=lambda value: value is None
    )
    pediatric: bool = Field(
        False, description="The trial enrolls ages 8 to 17 (dataset v4.1)", exclude_if=lambda value: not value
    )
    faker: Faker | None = Field(None, exclude=True, repr=False)

    @property
    def title(self) -> str:
        return (
            f"A Phase {self.phase}, Randomized, Double-Blind, Placebo-Controlled Study of {self.product} "
            f"in {'Children and Adolescents' if self.pediatric else 'Adults'} with {self.indication.capitalize()}"
        )

    @property
    def population(self) -> str:
        return "children and adolescents" if self.pediatric else "adults"

    @property
    def pi(self) -> Person:
        return next(p for p in self.people if p.role == Role.PRINCIPAL_INVESTIGATOR and p.delegation_end is None)

    @property
    def former_pi(self) -> Person | None:
        return next(
            (p for p in self.people if p.role == Role.PRINCIPAL_INVESTIGATOR and p.delegation_end is not None), None
        )

    def pi_on(self, day: date) -> Person:
        """The principal investigator on `day`: the former one up to the day the study changed hands."""
        former = self.former_pi
        return former if former and day <= former.delegation_end else self.pi

    @property
    def investigators(self) -> list[Person]:
        return [p for p in self.people if p.is_investigator]

    def on_duty(self, day: date, task: str) -> list[Person]:
        """People who may initial a record on `day`: delegated that day with the task code the record needs."""
        return [p for p in self.people if task in p.tasks and p.delegated_on(day)]

    def person(self, role: Role, index: int = 0) -> Person:
        return [p for p in self.people if p.role == role][index]

    @property
    def required_equipment(self) -> list[EquipmentKind]:
        return sorted({a.kind for a in self.assets})

    @property
    def implied_equipment(self) -> list[EquipmentKind]:
        return sorted({kind for procedure in self.procedures for kind in PROCEDURE_EQUIPMENT[procedure]})

    @property
    def current_protocol(self) -> tuple[str, date]:
        return self.protocol_versions[-1]

    @property
    def current_consent(self) -> tuple[str, date]:
        return self.consent_versions[-1]

    def approval(self, review: IrbReview) -> Approval:
        found = [a for a in self.approvals if a.review == review]
        assert len(found) == 1, f"expected one {review} approval, found {len(found)}"
        return found[0]

    def consent_stamp(self, version: str) -> date | None:
        """Sites stamp each consent version with the first IRB approval that covers it."""
        return min(
            (a.letter_date for a in self.approvals if a.approved and version in a.consent_versions), default=None
        )


def version_on(versions: list[tuple[str, date]], day: date) -> str:
    return [v for v, issued in versions if issued <= day][-1]


def records_plan(
    seed: int,
    *,
    as_of: date,
    siv: date,
    correspondence: dict[str, date],
    protocol_versions: list[tuple[str, date]],
    initial: date,
) -> RecordsPlan:
    """A separate random stream, so enabling the records never moves a date the legacy world drew."""
    rng = random.Random(f"{seed}:records")
    fake = Faker("en_US")
    fake.seed_instance(seed + 20_000)
    ago = lambda day, low, high: day - timedelta(days=rng.randint(low, high))
    cda, welcome = correspondence["cda_signed"], correspondence["welcome_letter"]
    ssv = cda + timedelta(days=rng.randint(2, 12))
    ssv_report = ssv + timedelta(days=rng.randint(3, 10))
    cta = max(welcome, ssv_report) + timedelta(days=rng.randint(2, 14))
    ind_received = ago(protocol_versions[0][1], 45, 90)
    ship = siv + timedelta(days=rng.randint(1, 3))
    budget = ago(cta, 3, 12)
    seats = [
        ("Chair", "MD", True, True),
        ("Vice Chair", "PhD", True, True),
        ("Physician", "MD", True, False),
        ("Physician", "MD", True, True),
        ("Pharmacist", "PharmD", True, True),
        ("Nurse", "RN", True, False),
        ("Community member", "", False, False),
        ("Attorney", "JD", False, False),
        ("Chaplain", "MDiv", False, True),
        ("Alternate physician", "MD", True, True),
    ]
    members = [
        IrbMember(
            name=f"{fake.first_name()} {fake.last_name()}",
            degrees=degrees or None,
            capacity=capacity,
            scientific=scientific,
            affiliated=affiliated,
            voting=not capacity.startswith("Alternate"),
        )
        for capacity, degrees, scientific, affiliated in seats
    ]
    insurance_start = ago(initial, 30, 60)
    return RecordsPlan(
        irb_members=members,
        roster_effective=ago(initial, 20, 120),
        site_selection_visit=ssv,
        site_selection_report=ssv_report,
        initiation_report=min(siv + timedelta(days=rng.randint(2, 4)), as_of),
        ind_received=ind_received,
        ind_letter=ind_received + timedelta(days=rng.randint(7, 14)),
        ind_may_proceed=ind_received + timedelta(days=30),
        service_agreement=ago(initial, 20, 50),
        cta_executed=cta,
        budget_date=budget if budget > ssv_report else ssv_report + timedelta(days=1),
        per_participant_usd=rng.choice([6200, 7800, 9400, 11500]),
        startup_fee_usd=rng.choice([4500, 6000, 7500]),
        insurer=rng.choice(INSURERS),
        policy_number=f"POL-{rng.randint(1000000, 9999999)}",
        insurance_issued=cta,
        insurance_start=insurance_start,
        insurance_end=max(insurance_start + timedelta(days=730), as_of + timedelta(days=540)),
        insurance_limit_usd=rng.choice([5_000_000, 10_000_000]),
        ad_medium=rng.choice(ADVERTISEMENT_MEDIA),
        ad_version_date=ago(initial, 10, 25),
        material_date=ago(initial, 8, 20),
        crf_date=protocol_versions[-1][1] + timedelta(days=rng.randint(1, 10)),
        crf_protocol_version=protocol_versions[-1][0],
        pharmacy_manual_date=ago(initial, 5, 15),
        label_date=ago(initial, 10, 20),
        unblinding_date=ago(initial, 5, 15),
        system_manual_date=ago(initial, 10, 40),
        materials_ship_date=siv + timedelta(days=rng.randint(0, 2)),
        ip_ship_date=ship,
        carrier=rng.choice(CARRIERS),
        lot=f"LOT-{rng.randint(10000, 99999)}",
        lot_expiry=as_of + timedelta(days=rng.randint(500, 900)),
        coa_release=ship - timedelta(days=rng.randint(20, 60)),
    )


def generate(
    seed: int,
    *,
    under_ind: bool = True,
    as_of: date | None = None,
    records: bool = False,
    staffing: str = "standard",
    long_documents: bool = False,
) -> World:
    rng = random.Random(seed)
    fake = Faker("en_US")
    fake.seed_instance(seed)
    as_of = as_of or date(2026, 12, 11) - timedelta(days=rng.randint(0, 40))
    activation = as_of + timedelta(days=rng.randint(14, 45))
    city, state, zip_code = rng.choice(SITE_CITIES)
    code, indication = rng.choice(INDICATIONS)
    sponsor = rng.choice(SPONSORS)
    initial = as_of - timedelta(days=rng.choice([rng.randint(150, 225), rng.randint(375, 520)]))
    v1 = initial - timedelta(days=rng.randint(20, 45))
    v2 = initial + timedelta(days=rng.randint(40, (as_of - initial).days - 75))
    amendment_approval = v2 + timedelta(days=rng.randint(14, 30))
    review_due = initial + timedelta(days=364)
    continuing_review = review_due - timedelta(days=rng.randint(10, 40)) if review_due < as_of else None
    siv = as_of - timedelta(days=rng.randint(5, 20))
    irb_name, irb_address = rng.choice(CENTRAL_IRBS)

    def person(role: Role) -> Person:
        investigator = role in (Role.PRINCIPAL_INVESTIGATOR, Role.SUB_INVESTIGATOR)
        first, middle, last = fake.first_name(), fake.first_name(), fake.last_name()
        license_number = f"{state}-{rng.randint(100000, 999999)}" if investigator else None
        license_expires = activation + timedelta(days=rng.randint(200, 700)) if investigator else None
        gcp_completed = as_of - timedelta(days=rng.randint(60, 900))
        cv_signed = as_of - timedelta(days=rng.randint(20, 500))
        start = siv + timedelta(days=rng.randint(0, 2))
        provider, course, prints_expiry = random.Random(f"{seed}:{first} {last}").choice(GCP_PROVIDERS)
        return Person(
            first=first,
            middle=middle,
            last=last,
            role=role,
            license_number=license_number,
            license_state=state if investigator else None,
            license_issued=(
                license_expires - timedelta(days=365 * random.Random(f"{first} {last}").randint(10, 22))
                if investigator
                else None
            ),
            license_expires=license_expires,
            gcp_provider=provider,
            gcp_course=course,
            gcp_completed=gcp_completed,
            gcp_expires=gcp_completed + timedelta(days=GCP_YEARS * 365) if prints_expiry else None,
            cv_signed=cv_signed,
            tasks=ROLE_TASKS[role],
            delegation_start=start,
            pi_authorized_on=start,
            trainings=[("2.0", siv)],
        )

    roles = (
        [Role.PRINCIPAL_INVESTIGATOR]
        + [Role.SUB_INVESTIGATOR] * rng.randint(2, 3)
        + [Role.COORDINATOR] * 2
        + [Role.NURSE] * rng.randint(2, 3)
        + [Role.PHARMACIST]
        + [Role.LAB_TECHNICIAN] * rng.randint(1, 2)
    )
    if staffing in ("large", "xlarge"):
        extra = random.Random(f"{seed}:staffing")
        roles += (
            [Role.SUB_INVESTIGATOR] * extra.randint(1, 2)
            + [Role.COORDINATOR]
            + [Role.NURSE] * extra.randint(2, 3)
            + [Role.PHARMACIST]
            + [Role.LAB_TECHNICIAN]
        )
        if staffing == "xlarge":
            roles += (
                [Role.SUB_INVESTIGATOR]
                + [Role.COORDINATOR] * extra.randint(1, 2)
                + [Role.NURSE] * extra.randint(3, 4)
                + [Role.PHARMACIST]
                + [Role.LAB_TECHNICIAN] * extra.randint(1, 2)
            )
        roles.sort(key=list(Role).index)
    local_lab = Lab(
        name=f"{city} {rng.choice(['Medical Center', 'University Hospital', 'Regional'])} Clinical Laboratory",
        address=Address(line=f"{rng.randint(100, 1999)} {fake.street_name()}", city=city, state=state, zip=zip_code),
        clia_number=f"{(rng.randint(10, 52), CLIA_STATE_CODES[state])[1]:02d}D{rng.randint(1000000, 9999999)}",
        clia_effective=(local_effective := as_of - timedelta(days=rng.randint(100, 500))),
        clia_expires=local_effective + timedelta(days=729),
        clia_type="accreditation",
        cap_number=str(rng.randint(1000000, 9999999)),
        cap_effective=local_effective + timedelta(days=30),
        normals_effective=local_effective + timedelta(days=60),
        analytes=[
            "Hemoglobin",
            "Hematocrit",
            "WBC",
            "Platelets",
            "Sodium",
            "Potassium",
            "Creatinine",
            "ALT",
            "AST",
            "Total bilirubin",
            "Glucose",
        ],
    )
    central_name, central_address = rng.choice(CENTRAL_LABS)
    central_lab = Lab(
        name=central_name,
        address=central_address,
        clia_number=(
            f"{(rng.randint(10, 52), CLIA_STATE_CODES[central_address.state])[1]:02d}D{rng.randint(1000000, 9999999)}"
        ),
        clia_effective=(central_effective := as_of - timedelta(days=rng.randint(100, 500))),
        clia_expires=central_effective + timedelta(days=729),
        cap_number=None,
        cap_effective=None,
        normals_effective=central_effective + timedelta(days=120),
        analytes=["HbA1c", "Lipid panel", "hs-CRP", "PK plasma concentration", "Anti-drug antibodies"],
    )
    kinds = rng.sample(
        [
            EquipmentKind.ECG,
            EquipmentKind.CENTRIFUGE,
            EquipmentKind.FREEZER,
            EquipmentKind.REFRIGERATOR,
            EquipmentKind.SCALE,
        ],
        k=rng.randint(3, 4),
    )
    assets = []
    for kind in kinds:
        description, prefix = EQUIPMENT_DESCRIPTIONS[kind]
        assets.append(
            Asset(
                asset_id=f"{prefix}-{rng.randint(100, 999)}",
                kind=kind,
                description=description,
                serial=f"SN{rng.randint(10000000, 99999999)}",
                calibrated=(calibrated := as_of - timedelta(days=rng.randint(20, 180))),
                next_due=calibrated + timedelta(days=365),
            )
        )
    procedures = ["vital_signs", *(OPTIONAL_PROCEDURES[kind] for kind in kinds)]
    implied = {kind for procedure in procedures for kind in PROCEDURE_EQUIPMENT[procedure]}
    closure = random.Random(f"{seed}:implied-equipment")
    for kind in sorted(implied - set(kinds)):
        description, prefix = EQUIPMENT_DESCRIPTIONS[kind]
        assets.append(
            Asset(
                asset_id=f"{prefix}-{closure.randint(100, 999)}",
                kind=kind,
                description=description,
                serial=f"SN{closure.randint(10000000, 99999999)}",
                calibrated=(calibrated := as_of - timedelta(days=closure.randint(20, 180))),
                next_due=calibrated + timedelta(days=365),
            )
        )
    picker = random.Random(f"{seed}:protocol-tests")
    central_tests = picker.sample(central_lab.analytes[:3], k=picker.randint(1, 3))
    if "pk_processing" in procedures or "plasma_storage" in procedures:
        central_tests.append("PK plasma concentration")
    local_tests = picker.sample(local_lab.analytes, k=8)
    protocol_tests = {
        "local": [a for a in local_lab.analytes if a in local_tests],
        "central": [a for a in central_lab.analytes if a in central_tests],
    }
    letters = random.Random(f"{seed}:correspondence")
    correspondence = {
        "cda_signed": (cda := initial - timedelta(days=letters.randint(60, 120))),
        "welcome_letter": cda + timedelta(days=letters.randint(14, 30)),
        "siv_confirmation": siv - timedelta(days=letters.randint(14, 30)),
        "ip_notice": as_of - timedelta(days=letters.randint(0, 4)),
    }
    staff = Faker("en_US")
    staff.seed_instance(seed + 10_000)
    sponsor_contacts = {
        "clinical_operations_manager": f"{staff.first_name()} {staff.last_name()}",
        "clinical_research_associate": f"{staff.first_name()} {staff.last_name()}",
    }
    rng_sign = random.Random(f"{seed}:protocol-signed").randint(2, 12)
    protocol_versions = [("1.0", v1), ("2.0", v2)]
    consent_versions = [("1.0", v1 + timedelta(days=10)), ("2.0", v2 + timedelta(days=7))]

    approved_protocol = [("1.0", initial), ("2.0", amendment_approval)]
    approved_consent = [("1.0", initial), ("2.0", amendment_approval)]

    def approval(review: IrbReview, day: date, expires: date | None) -> Approval:
        return Approval(
            review=review,
            letter_date=day,
            expires=expires,
            protocol_version=version_on(approved_protocol, day),
            consent_versions=[version_on(approved_consent, day)],
        )

    approvals = [
        approval(IrbReview.INITIAL, initial, initial + timedelta(days=364)),
        approval(IrbReview.AMENDMENT, amendment_approval, None),
    ]
    if continuing_review:
        approvals.append(
            approval(IrbReview.CONTINUING_REVIEW, continuing_review, continuing_review + timedelta(days=364))
        )
    approvals.sort(key=lambda a: a.letter_date)
    v2_signed = min(v2 + timedelta(days=rng_sign), *(a.letter_date for a in approvals if a.protocol_version == "2.0"))
    plan = None
    if records:
        plan = records_plan(
            seed,
            as_of=as_of,
            siv=siv,
            correspondence=correspondence,
            protocol_versions=protocol_versions,
            initial=initial,
        )
    world = World(
        seed=seed,
        as_of=as_of,
        activation_date=activation,
        sponsor=sponsor,
        product=code,
        indication=indication,
        protocol_number=f"{code.split('-')[0]}-{rng.randint(200, 399)}-{rng.randint(1, 9):02d}",
        ind_number=f"{rng.randint(100, 165)},{rng.randint(100, 999)}" if under_ind else None,
        phase=rng.choice(["2", "2", "3"]),
        protocol_versions=protocol_versions,
        consent_versions=consent_versions,
        ib_edition=(
            str(rng.randint(3, 9)),
            min(as_of - timedelta(days=rng.randint(90, 300)), initial - timedelta(days=30)),
        ),
        site_name=rng.choice(SITE_NAMES).format(city=city),
        site_address=Address(line=f"{rng.randint(10, 999)} {fake.street_name()}", city=city, state=state, zip=zip_code),
        irb_name=irb_name,
        irb_address=irb_address,
        approvals=approvals,
        protocol_signed={
            "1.0": initial - timedelta(days=10),
            "2.0": v2_signed,
        },
        form1572_signed=amendment_approval + timedelta(days=5),
        disclosures_signed=amendment_approval + timedelta(days=7),
        siv_date=siv,
        people=[person(role) for role in roles],
        labs=[local_lab, central_lab],
        assets=assets,
        procedures=procedures,
        protocol_tests=protocol_tests,
        irb_names_former_pi=False,
        sponsor_policy=None,
        correspondence=correspondence,
        sponsor_contacts=sponsor_contacts,
        date_style=rng.choice(["iso", "us", "long", "dmy"]),
        records=plan,
        planned_enrollment=random.Random(f"{seed}:enrollment").choice([180, 240, 300, 360]),
        study_phone=f"({AREA_CODES[city]}) 555-{random.Random(f'{seed}:phone').randint(1000, 9999)}",
        faker=fake,
        long_documents=long_documents,
    )
    if staffing in ("large", "xlarge"):
        _staff_history(world, initial, 6 if staffing == "xlarge" else 3)
    return world


def _staff_history(w: World, initial: date, joiners: int = 3) -> None:
    """A larger team trains in waves: investigators at the investigator meeting on version 1.0, and some staff join
    after the initiation visit, so the delegation and training logs carry real history."""
    rng = random.Random(f"{w.seed}:history")
    meeting = initial + timedelta(days=rng.randint(5, 20))
    for p in w.investigators:
        p.trainings = [("1.0", meeting), *p.trainings]
    late = [p for p in w.people if not p.is_investigator and p.role != Role.PHARMACIST]
    for p in rng.sample(late, k=min(joiners, len(late))):
        if (w.as_of - w.siv_date).days < 6:
            break
        start = w.siv_date + timedelta(days=rng.randint(3, (w.as_of - w.siv_date).days - 1))
        p.delegation_start = p.pi_authorized_on = start
        p.trainings = [(version, start) for version, _ in p.trainings]
        p.attended_siv = False
