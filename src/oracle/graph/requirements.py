from oracle.graph.contract import Compare, Match, Rule, Var, absent, match

STUDY = "study"
subject = Var("subject")
path = Var("path")
related = Var("related")
protocol_path = Var("protocol_path")
name = Var("name")
version = Var("version")
version_label = Var("version_label")
versions = Var("versions")
person = Var("person")
claimed = Var("claimed")
claimed_name = Var("claimed_name")
equipment = Var("equipment")
asset = Var("asset")
asset_label = Var("asset_label")
expires = Var("expires")
activation = Var("activation")
warning = Var("warning")
warning_days = Var("warning_days")
start = Var("start")
trained = Var("trained")
signed = Var("signed")
cutoff = Var("cutoff")
months = Var("months")
certifier = Var("certifier")
lab = Var("lab")
mismatch = Var("mismatch")
site_state = Var("site_state")
states = Var("states")
determinations = Var("determinations")
irb_names = Var("irb_names")
authorized_on = Var("authorized_on")
role = Var("role")
tasks = Var("tasks")
form_path = Var("form_path")
approved = Var("approved")
tests = Var("tests")
system = Var("system")
access = Var("access")
gaps = Var("gaps")
on = Var("on")
recorded = Var("recorded")
expected = Var("expected")
shipped = Var("shipped")
reference = Var("reference")
detail = Var("detail")

study = match("study")
investigator = match("investigator", subject=subject, name=name)
delegated = match("delegate", subject=subject, name=name, path=path)
current_protocol = match(
    "protocol", version_recorded=True, version=version, version_label=version_label, path=protocol_path
)
listed_lab = match("listed_lab", lab=lab, subject=subject, name=name, path=path)


def lapse(
    kind: str,
    expired: str,
    soon: str,
    what: str,
    *scope: Match,
    evidence: tuple[Var, ...] = (path,),
    **fields: Var,
) -> tuple[Rule, Rule]:
    credential = match(kind, subject=subject, expires=expires, path=path, **fields)
    dates = match("dates", activation=activation, warning=warning, warning_days=warning_days)
    return (
        Rule(
            expired,
            subject,
            (*scope, credential, dates, Compare("<", expires, activation)),
            evidence,
            message=what + " expires on {expires}, before planned activation on {activation}",
            blocks_on=expires,
        ),
        Rule(
            soon,
            subject,
            (*scope, credential, dates, Compare(">=", expires, activation), Compare("<", expires, warning)),
            evidence,
            message=what + " expires on {expires}, within {warning_days} days of activation",
            blocks_on=expires,
        ),
    )


RULES = (
    Rule("protocol.missing", STUDY, (study, absent(match("protocol"))), message="No protocol document found"),
    Rule(
        "protocol.signature_missing",
        STUDY,
        (
            match("protocol", version=version, version_label=version_label, path=path, signature_pages=related),
            absent(match("protocol_signature", version=version, signed=True)),
        ),
        (path, related),
        message="No signed investigator signature page for protocol version {version_label}",
    ),
    Rule(
        "ib.missing",
        STUDY,
        (match("protocol"), absent(match("ib"))),
        message="No Investigator's Brochure found",
    ),
    Rule(
        "irb.approval_missing",
        STUDY,
        (match("study", irb_letters=related, irb_determinations=determinations), absent(match("approval"))),
        (related,),
        message="No IRB approval letter found. IRB determinations present are {determinations}",
    ),
    Rule(
        "irb.protocol_version_not_approved",
        STUDY,
        (
            current_protocol,
            match("approval_set", paths=related, protocol_versions=versions),
            absent(match("approval", protocol=version)),
        ),
        (protocol_path, related),
        message="Current protocol is version {version_label}. IRB-approved protocol versions are {versions}",
    ),
    Rule(
        "irb.consent_version_not_approved",
        STUDY,
        (
            match("consent", version=version, version_label=version_label, path=path),
            match("approval_set", paths=related, consent_versions=versions),
            absent(match("consent_approval", version=version)),
        ),
        (path, related),
        message="Consent form is version {version_label}. IRB-approved consent versions are {versions}",
    ),
    Rule(
        "irb.site_mismatch",
        STUDY,
        (
            match("approval_site", status="differs", site=name, claimed_site=claimed_name, path=path),
            absent(match("approval_site", status="agrees")),
            absent(match("approval_site", status="unnamed")),
        ),
        (path,),
        message="IRB approval names {claimed_name}. This site is {name}",
    ),
    *lapse("latest_approval", "irb.approval_expired", "irb.approval_expiring_soon", "IRB approval"),
    Rule(
        "form1572.missing",
        STUDY,
        (study, absent(match("form"))),
        message="IND study has no Form FDA 1572",
    ),
    Rule(
        "form1572.unsigned",
        STUDY,
        (match("form", path=path, signed=False),),
        (path,),
        message="Form FDA 1572 is missing the investigator signature or date",
    ),
    Rule(
        "form1572.irb_mismatch",
        STUDY,
        (
            match("form", path=path, irb_name=name),
            match("irb_identity"),
            match("approval_set", paths=related, irb_names=irb_names),
            absent(match("irb_identity", agrees=True)),
        ),
        (path, related),
        message="Form FDA 1572 lists {name}. IRB approvals came from {irb_names}",
    ),
    Rule(
        "form1572.signer_mismatch",
        STUDY,
        (
            match(
                "form", path=path, investigator=person, investigator_name=name, signer=claimed, signer_name=claimed_name
            ),
            Compare("!=", person, claimed),
        ),
        (path,),
        message="Form FDA 1572 section 1 names {name}. {claimed_name} signed it",
    ),
    Rule(
        "form1572.protocol_mismatch",
        STUDY,
        (
            match("protocol", number=person, number_label=name, path=protocol_path),
            match("form", path=path, protocol_number=claimed, protocol_label=claimed_name),
            Compare("!=", person, claimed),
        ),
        (path, protocol_path),
        message="Form FDA 1572 is for protocol {claimed_name}. The binder's protocol is {name}",
    ),
    Rule(
        "pi.identity_mismatch",
        STUDY,
        (
            match("canonical_pi", person=person, name=name),
            match("pi_claim", person=claimed, name=claimed_name, path=path),
            Compare("!=", person, claimed),
        ),
        (path,),
        message="Most records name {name} as PI. The record at {path} names {claimed_name}",
    ),
    Rule(
        "form1572.subinvestigator_not_listed",
        subject,
        (
            match("investigator", subject=subject, name=name, subinvestigator=True, delegation=related),
            match("form", path=path),
            absent(match("form_listing", subject=subject)),
        ),
        (path, related),
        message="{name} is delegated as a sub-investigator and is missing from Form FDA 1572 section 6",
    ),
    Rule(
        "cv.missing",
        subject,
        (investigator, absent(match("cv", subject=subject))),
        message="No CV for investigator {name}",
    ),
    Rule(
        "cv.unsigned",
        subject,
        (match("cv", subject=subject, name=name, path=path, signed=False),),
        (path,),
        message="CV for {name} is missing a signature or date",
    ),
    Rule(
        "cv.stale",
        subject,
        (
            match("cv", subject=subject, name=name, path=path, signed_on=signed),
            match("dates", cv_cutoff=cutoff, cv_months=months),
            Compare("<", signed, cutoff),
        ),
        (path,),
        message="CV for {name} dated {signed} is older than {months} months at activation",
    ),
    Rule(
        "license.missing",
        subject,
        (investigator, absent(match("license", subject=subject))),
        message="No medical license for investigator {name}",
    ),
    Rule(
        "license.state_mismatch",
        subject,
        (
            match("license", subject=subject, name=name, paths=related, states=states),
            match("study", site_state=site_state),
            absent(match("local_license", subject=subject)),
        ),
        (related,),
        message="{name} holds a medical license in {states}. The site is in {site_state}",
    ),
    *lapse("local_license", "license.expired", "license.expiring_soon", "Medical license for {name}", name=name),
    Rule(
        "financial_disclosure.missing",
        subject,
        (investigator, absent(match("disclosure", subject=subject))),
        message="No financial disclosure for investigator {name}",
    ),
    Rule(
        "delegation.log_missing",
        STUDY,
        (study, absent(match("delegation_log"))),
        message="No delegation of authority log found",
    ),
    Rule(
        "delegation.pi_authorization_missing",
        subject,
        (match("delegate", subject=subject, name=name, authorized=False, pending=False, path=path),),
        (path,),
        message="Delegation of {name} has no PI authorization",
    ),
    Rule(
        "delegation.pi_authorization_pending",
        subject,
        (match("delegate", subject=subject, name=name, authorized=False, pending=True, path=path),),
        (path,),
        message="Delegation of {name} has no PI authorization yet",
    ),
    Rule(
        "training.gcp_missing",
        subject,
        (delegated, absent(match("gcp", subject=subject))),
        message="No GCP certificate for {name}",
    ),
    *lapse("gcp", "training.gcp_expired", "training.gcp_expiring_soon", "GCP training for {name}", name=name),
    Rule(
        "training.protocol_missing",
        subject,
        (delegated, absent(match("training_history", subject=subject))),
        (path,),
        message="No protocol training record for {name}",
    ),
    Rule(
        "training.protocol_version_outdated",
        subject,
        (
            delegated,
            match("training_history", subject=subject, paths=related, versions=versions),
            current_protocol,
            absent(match("training", subject=subject, version=version)),
        ),
        (related,),
        message="{name} trained on protocol version {versions}. The current version is {version_label}",
    ),
    Rule(
        "delegation.authorized_after_start",
        subject,
        (
            match("delegate", subject=subject, name=name, start=start, authorized_on=authorized_on, path=path),
            Compare(">", authorized_on, start),
        ),
        (path,),
        message="{name} starts delegated duties on {start} but the PI authorized them on {authorized_on}",
        blocks_on=start,
    ),
    Rule(
        "delegation.task_outside_role",
        subject,
        (
            match("delegate", subject=subject, name=name, investigator=False, role=role, path=path),
            match("investigator_tasks", subject=subject, tasks=tasks),
        ),
        (path,),
        message="{name} ({role}) is delegated investigator-only task(s) {tasks}",
    ),
    Rule(
        "training.after_delegation_start",
        subject,
        (
            match("delegate", subject=subject, name=name, start=start, path=path),
            match("training_history", subject=subject, paths=related, first_trained=trained),
            Compare(">", trained, start),
        ),
        (path, related),
        message="{name} began delegated duties on {start}. The earliest training record is dated {trained}",
        blocks_on=start,
    ),
    Rule(
        "training.before_irb_approval",
        subject,
        (
            match("delegate", subject=subject, name=name),
            match("training", subject=subject, version=version, trained_on=trained, path=path),
            match("protocol_approval", version=version, approved_on=approved, path=related),
            Compare("<", trained, approved),
        ),
        (path, related),
        message="{name} trained on {trained}. The IRB approved that protocol version on {approved}",
        blocks_on=approved,
    ),
    Rule(
        "identity.staff_name_mismatch",
        subject,
        (match("name_conflict", subject=subject, name=name, claimed_name=claimed_name, path=path),),
        (path,),
        message="{name} is on file, but a record names {claimed_name}",
    ),
    Rule(
        "document.version_missing",
        subject,
        (match("versioned_document", subject=subject, document=role, complete=False, path=path),),
        (path,),
        message="The {role} on file lacks a version or a version date",
    ),
    Rule(
        "lab.normal_ranges_wrong_lab",
        subject,
        (match("unknown_lab_ranges", subject=subject, name=name, path=path),),
        (path,),
        message="Normal ranges are for {name}, which no other record in the binder names",
    ),
    Rule(
        "form1572.lab_not_listed",
        subject,
        (
            match("protocol_lab", subject=subject, name=name, path=path),
            match("form", path=form_path),
            absent(match("listed_lab", subject=subject)),
        ),
        (path, form_path),
        message="The protocol sends samples to {name}, which is not listed in Form 1572 section 4",
    ),
    Rule(
        "lab.certificate_missing",
        subject,
        (listed_lab, absent(match("lab_candidate", lab=lab))),
        (path,),
        message="No CLIA/CAP certificate for {name}",
    ),
    Rule(
        "lab.identity_mismatch",
        subject,
        (
            listed_lab,
            match("lab_candidate", lab=lab, paths=related, name=claimed_name, mismatch=mismatch),
            absent(match("lab_certificate", lab=lab)),
        ),
        (path, related),
        message=(
            "Form FDA 1572 lists {name}. The closest certificate lists {claimed_name} with a different {mismatch}"
        ),
    ),
    Rule(
        "lab.normal_ranges_missing",
        subject,
        (listed_lab, absent(match("lab_normal_ranges", lab=lab))),
        (path,),
        message="No normal ranges for {name}",
    ),
    Rule(
        "lab.normal_ranges_incomplete",
        subject,
        (match("lab_ranges_gap", subject=subject, name=name, tests=tests, path=path),),
        (path,),
        message="Ranges for {name} omit protocol test(s) {tests}",
    ),
    Rule(
        "lab.certificate_type_insufficient",
        subject,
        (match("lab_waiver_gap", subject=subject, name=name, tests=tests, path=path),),
        (path,),
        message="{name} holds a Certificate of Waiver but runs nonwaived test(s) {tests}",
    ),
    *lapse(
        "lab_certificate",
        "lab.certificate_expired",
        "lab.certificate_expiring_soon",
        "{certifier} certificate for {name}",
        name=name,
        certifier=certifier,
    ),
    Rule(
        "equipment.calibration_missing",
        subject,
        (
            match("required_equipment", equipment=equipment, subject=subject, path=path),
            absent(match("calibration", equipment=equipment)),
        ),
        (path,),
        message="Protocol requires {equipment}. No associated calibration record was found",
    ),
    *lapse(
        "calibration",
        "equipment.calibration_overdue",
        "equipment.calibration_due_soon",
        "Calibration of {equipment} {asset_label}",
        match("required_equipment", equipment=equipment, path=protocol_path),
        evidence=(path, protocol_path),
        equipment=equipment,
        asset_label=asset_label,
    ),
    Rule(
        "equipment.id_mismatch",
        subject,
        (
            match("required_equipment", equipment=equipment, path=protocol_path),
            match("calibration", equipment=equipment, subject=subject, path=path, asset=asset, asset_label=asset_label),
            match("inventory", paths=related),
            absent(match("inventory_asset", asset=asset)),
        ),
        (path, related, protocol_path),
        message="Calibration record for asset {asset_label} matches no inventoried asset",
    ),
    Rule(
        "irb.composition_invalid",
        STUDY,
        (match("roster_gap", path=path, gaps=gaps),),
        (path,),
        message="IRB roster shows {gaps}",
    ),
    Rule(
        "advertisement.not_irb_approved",
        STUDY,
        (match("advertisement_gap", path=path),),
        (path,),
        message="Advertisement {path} lacks IRB approval of its current version",
    ),
    Rule(
        "agreement.cta_missing",
        STUDY,
        (match("start_up_file"), absent(match("cta"))),
        message="No clinical trial agreement found",
    ),
    Rule(
        "agreement.cta_not_executed",
        STUDY,
        (match("cta", path=path, executed=False), absent(match("cta", executed=True))),
        (path,),
        message="The clinical trial agreement {path} is not signed by both parties",
    ),
    Rule(
        "blinding.emergency_procedure_missing",
        STUDY,
        (match("start_up_file"), match("blinded_study", path=path), absent(match("unblinding_procedure"))),
        (path,),
        message="The protocol describes a blinded study but no emergency unblinding procedure is on file",
    ),
    Rule(
        "training.system_missing",
        subject,
        (
            match("start_up_file"),
            match("system_duty", subject=subject, name=name, system=system),
            absent(match("system_training", subject=subject, system=system)),
        ),
        message="{name} is delegated {system} tasks but has no {system} training record",
    ),
    Rule(
        "training.system_after_access",
        subject,
        (
            match("system_duty", subject=subject, name=name, system=system),
            match("system_training", subject=subject, system=system, trained_on=trained, access=access, path=path),
            Compare("<", access, trained),
        ),
        (path,),
        message="{name} had {system} access on {access} and trained on {trained}",
        blocks_on=access,
    ),
    Rule(
        "ip_label.caution_statement_missing",
        STUDY,
        (match("ip_label", path=path, caution=False),),
        (path,),
        message="The sample investigational product label omits the federal caution statement",
    ),
    Rule(
        "delegation.task_not_permitted_by_sponsor",
        subject,
        (
            match(
                "sponsor_task_violation", subject=subject, name=name, role=role, tasks=tasks, path=path, matrix=related
            ),
        ),
        (path, related),
        message="{name} ({role}) is delegated task(s) {tasks}, which the sponsor task matrix gives to other roles",
    ),
    Rule(
        "ip.accountability_balance_mismatch",
        STUDY,
        (match("ledger_break", path=path, on=on, recorded=recorded, expected=expected),),
        (path,),
        message="IP accountability record does not reconcile: {on} balance {recorded}, expected {expected}",
    ),
    Rule(
        "ip.accountability_receipt_mismatch",
        STUDY,
        (match("receipt_gap", path=path, recorded=recorded, shipped=shipped),),
        (path,),
        message="IP accountability record does not reconcile: received {recorded} on the record, {shipped} on the "
        "shipment receipts",
    ),
    Rule(
        "deviation.irb_submission_overdue",
        subject,
        (
            match(
                "late_deviation_report",
                subject=subject,
                reference=reference,
                message=detail,
                path=path,
                related=related,
            ),
        ),
        (path, related),
        message="{detail}",
    ),
    Rule(
        "training.task_credential_lapsed",
        subject,
        (match("task_credential_gap", subject=subject, message=detail, path=path, related=related),),
        (path, related),
        message="{detail}",
    ),
    Rule(
        "delegation.log_entry_not_delegated",
        subject,
        (match("undelegated_log_entry", subject=subject, message=detail, on=on, path=path, related=related),),
        (related, path),
        message="{detail}",
        blocks_on=on,
    ),
)
