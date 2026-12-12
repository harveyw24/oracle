from prototypes.graph_bakeoff.contract import Compare, Match, Rule, Var, absent, match

STUDY = "study"
subject = Var("subject")
path = Var("path")
related = Var("related")
version = Var("version")
person = Var("person")
claimed = Var("claimed")
equipment = Var("equipment")
asset = Var("asset")
expires = Var("expires")
activation = Var("activation")
warning = Var("warning")
start = Var("start")
trained = Var("trained")
earliest = Var("earliest")
signed = Var("signed")
cutoff = Var("cutoff")

study = match("study")
ind = match("study", ind=True)
investigator = match("investigator", subject=subject)
approved = match("approval", path=related)
training = match("training", subject=subject, path=path)
delegated = match("delegate", subject=subject)


def lapse(kind: str, expired: str, soon: str, *scope: Match, **fields: Var) -> tuple[Rule, Rule]:
    credential = match(kind, subject=subject, expires=expires, path=path, **fields)
    dates = match("dates", activation=activation, warning=warning)
    return (
        Rule(expired, subject, (*scope, credential, dates, Compare("<", expires, activation)), (path,)),
        Rule(
            soon,
            subject,
            (*scope, credential, dates, Compare(">=", expires, activation), Compare("<", expires, warning)),
            (path,),
        ),
    )


RULES = (
    Rule("irb.approval_missing", STUDY, (match("study", irb_letters=path), absent(match("approval"))), (path,)),
    Rule(
        "irb.protocol_version_not_approved",
        STUDY,
        (match("protocol", version=version, path=path), approved, absent(match("approval", protocol=version))),
        (path, related),
    ),
    Rule(
        "irb.consent_version_not_approved",
        STUDY,
        (match("consent", version=version, path=path), approved, absent(match("consent_approval", version=version))),
        (path, related),
    ),
    *lapse("latest_approval", "irb.approval_expired", "irb.approval_expiring_soon"),
    Rule("form1572.missing", STUDY, (ind, absent(match("form")))),
    Rule("form1572.unsigned", STUDY, (ind, match("form", path=path, signed=False)), (path,)),
    Rule(
        "form1572.irb_mismatch",
        STUDY,
        (ind, match("form", path=path), match("irb_identity"), approved, absent(match("irb_identity", agrees=True))),
        (path, related),
    ),
    Rule(
        "pi.identity_mismatch",
        STUDY,
        (
            match("canonical_pi", person=person),
            match("pi_claim", person=claimed, path=path),
            Compare("!=", person, claimed),
        ),
        (path,),
    ),
    Rule(
        "form1572.subinvestigator_not_listed",
        subject,
        (
            ind,
            match("investigator", subject=subject, subinvestigator=True),
            match("form", path=path),
            absent(match("form_listing", subject=subject)),
        ),
        (path,),
    ),
    Rule("cv.missing", subject, (investigator, absent(match("cv", subject=subject)))),
    Rule(
        "cv.unsigned",
        subject,
        (match("cv", subject=subject, path=path), absent(match("cv", subject=subject, signed=signed))),
        (path,),
    ),
    Rule(
        "cv.stale",
        subject,
        (
            match("cv", subject=subject, path=path, signed=signed),
            match("dates", cv_cutoff=cutoff),
            Compare("<", signed, cutoff),
        ),
        (path,),
    ),
    Rule("license.missing", subject, (investigator, absent(match("license", subject=subject)))),
    Rule(
        "license.state_mismatch",
        subject,
        (match("license", subject=subject, path=path), absent(match("local_license", subject=subject))),
        (path,),
    ),
    *lapse("local_license", "license.expired", "license.expiring_soon"),
    Rule("financial_disclosure.missing", subject, (ind, investigator, absent(match("disclosure", subject=subject)))),
    Rule("delegation.log_missing", STUDY, (study, absent(match("delegation_log")))),
    Rule(
        "delegation.pi_authorization_missing",
        subject,
        (match("delegate", subject=subject, authorized=False, path=path),),
        (path,),
    ),
    Rule("training.gcp_missing", subject, (delegated, absent(match("gcp", subject=subject)))),
    *lapse("gcp", "training.gcp_expired", "training.gcp_expiring_soon"),
    Rule(
        "training.protocol_missing",
        subject,
        (match("delegate", subject=subject, path=path), absent(match("training", subject=subject))),
        (path,),
    ),
    Rule(
        "training.protocol_version_outdated",
        subject,
        (training, match("protocol", version=version), absent(match("training", subject=subject, version=version))),
        (path,),
    ),
    Rule(
        "training.after_delegation_start",
        subject,
        (
            match("delegate", subject=subject, start=start, path=related),
            match("training", subject=subject, trained=trained),
            Compare(">", trained, start),
            absent(match("training", subject=subject, trained=earliest), Compare("<=", earliest, start)),
            training,
        ),
        (related, path),
    ),
    Rule(
        "lab.certificate_missing",
        subject,
        (match("listed_lab", subject=subject, path=path), absent(match("lab_candidate", subject=subject))),
        (path,),
    ),
    *lapse("lab_certificate", "lab.certificate_expired", "lab.certificate_expiring_soon"),
    Rule(
        "equipment.calibration_missing",
        subject,
        (
            match("required_equipment", equipment=equipment, subject=subject, path=path),
            absent(match("calibration", equipment=equipment)),
        ),
        (path,),
    ),
    *lapse(
        "calibration",
        "equipment.calibration_overdue",
        "equipment.calibration_due_soon",
        match("required_equipment", equipment=equipment),
        equipment=equipment,
    ),
)

INVENTORY_RULE = Rule(
    "equipment.id_mismatch",
    subject,
    (
        match("required_equipment", equipment=equipment),
        match("calibration", equipment=equipment, subject=subject, path=path, asset=asset),
        match("inventory", path=related),
        absent(match("inventory", asset=asset)),
    ),
    (path, related),
)
