"""A coherent, seeded study world from which every binder document is derived."""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from faker import Faker

from oracle.documents import Address, EquipmentKind, Role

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


@dataclass
class Person:
    first: str
    middle: str
    last: str
    role: Role
    license_number: str | None
    license_expires: date | None
    gcp_completed: date
    cv_signed: date
    delegation_start: date

    @property
    def name(self) -> str:
        return f"{self.first} {self.last}"

    @property
    def formal(self) -> str:
        return f"{self.first} {self.middle[0]}. {self.last}, {ROLE_CREDENTIAL[self.role]}"

    @property
    def is_investigator(self) -> bool:
        return self.role in (Role.PRINCIPAL_INVESTIGATOR, Role.SUB_INVESTIGATOR)


@dataclass
class Lab:
    name: str
    address: Address
    clia_number: str
    clia_effective: date
    cap_number: str | None
    analytes: list[str]

    @property
    def clia_expires(self) -> date:
        return self.clia_effective + timedelta(days=730 - 1)


@dataclass
class Asset:
    asset_id: str
    kind: EquipmentKind
    description: str
    serial: str
    calibrated: date


@dataclass
class World:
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
    irb_initial_date: date
    irb_approval_date: date
    irb_continuing_review_date: date | None
    siv_date: date
    people: list[Person]
    labs: list[Lab]
    assets: list[Asset]
    date_style: str
    faker: Faker = field(repr=False)

    @property
    def title(self) -> str:
        return (
            f"A Phase {self.phase}, Randomized, Double-Blind, Placebo-Controlled Study of {self.product} "
            f"in Adults with {self.indication.capitalize()}"
        )

    @property
    def pi(self) -> Person:
        return next(p for p in self.people if p.role == Role.PRINCIPAL_INVESTIGATOR)

    @property
    def investigators(self) -> list[Person]:
        return [p for p in self.people if p.is_investigator]

    def person(self, role: Role, index: int = 0) -> Person:
        return [p for p in self.people if p.role == role][index]

    @property
    def required_equipment(self) -> list[EquipmentKind]:
        return sorted({a.kind for a in self.assets})

    @property
    def current_protocol(self) -> tuple[str, date]:
        return self.protocol_versions[-1]

    @property
    def current_consent(self) -> tuple[str, date]:
        return self.consent_versions[-1]

    @property
    def irb_expires(self) -> date:
        return (self.irb_continuing_review_date or self.irb_initial_date) + timedelta(days=364)

    def version_on(self, versions: list[tuple[str, date]], day: date) -> str:
        return [v for v, issued in versions if issued <= day][-1]


def generate(seed: int, *, under_ind: bool = True, as_of: date | None = None) -> World:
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
        return Person(
            first=fake.first_name(),
            middle=fake.first_name(),
            last=fake.last_name(),
            role=role,
            license_number=f"{state}-{rng.randint(100000, 999999)}" if investigator else None,
            license_expires=activation + timedelta(days=rng.randint(200, 700)) if investigator else None,
            gcp_completed=as_of - timedelta(days=rng.randint(60, 900)),
            cv_signed=as_of - timedelta(days=rng.randint(20, 500)),
            delegation_start=siv + timedelta(days=rng.randint(0, 2)),
        )

    roles = (
        [Role.PRINCIPAL_INVESTIGATOR]
        + [Role.SUB_INVESTIGATOR] * rng.randint(2, 3)
        + [Role.COORDINATOR] * 2
        + [Role.NURSE] * rng.randint(2, 3)
        + [Role.PHARMACIST]
        + [Role.LAB_TECHNICIAN] * rng.randint(1, 2)
    )
    local_lab = Lab(
        name=f"{city} {rng.choice(['Medical Center', 'University Hospital', 'Regional'])} Clinical Laboratory",
        address=Address(line=f"{rng.randint(100, 1999)} {fake.street_name()}", city=city, state=state, zip=zip_code),
        clia_number=f"{rng.randint(10, 52):02d}D{rng.randint(1000000, 9999999)}",
        clia_effective=as_of - timedelta(days=rng.randint(100, 500)),
        cap_number=str(rng.randint(1000000, 9999999)),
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
        clia_number=f"{rng.randint(10, 52):02d}D{rng.randint(1000000, 9999999)}",
        clia_effective=as_of - timedelta(days=rng.randint(100, 500)),
        cap_number=None,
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
                calibrated=as_of - timedelta(days=rng.randint(20, 180)),
            )
        )
    return World(
        seed=seed,
        as_of=as_of,
        activation_date=activation,
        sponsor=sponsor,
        product=code,
        indication=indication,
        protocol_number=f"{code.split('-')[0]}-{rng.randint(200, 399)}-{rng.randint(1, 9):02d}",
        ind_number=f"{rng.randint(100, 165)},{rng.randint(100, 999)}" if under_ind else None,
        phase=rng.choice(["2", "2", "3"]),
        protocol_versions=[("1.0", v1), ("2.0", v2)],
        consent_versions=[("1.0", v1 + timedelta(days=10)), ("2.0", v2 + timedelta(days=7))],
        ib_edition=(str(rng.randint(3, 9)), as_of - timedelta(days=rng.randint(90, 300))),
        site_name=rng.choice(SITE_NAMES).format(city=city),
        site_address=Address(line=f"{rng.randint(10, 999)} {fake.street_name()}", city=city, state=state, zip=zip_code),
        irb_name=irb_name,
        irb_address=irb_address,
        irb_initial_date=initial,
        irb_approval_date=amendment_approval,
        irb_continuing_review_date=continuing_review,
        siv_date=siv,
        people=[person(role) for role in roles],
        labs=[local_lab, central_lab],
        assets=assets,
        date_style=rng.choice(["iso", "us", "long", "dmy"]),
        faker=fake,
    )
