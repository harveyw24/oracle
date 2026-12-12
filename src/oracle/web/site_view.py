"""The site board: roles, person documents, study entities and facilities with requirement chips on what they constrain.

The schema and a binder share one structure: sections of blocks (role cards with their document pills), spine nodes
in columns, edges between them, and chips that carry a requirement (schema: tier, binder: status).
"""

from pathlib import PurePosixPath

from oracle.graph.catalog_requirements import LAB_DIRECTOR, PI, SUB, catalog
from oracle.graph.codify import rule_text
from oracle.graph.profiles import PROFILES, ProfileId

STAFF = ("coordinator", "nurse", "pharmacist", "lab_technician", "regulatory_coordinator")
GROUPS = (
    ("investigators", "Investigators", (PI, SUB)),
    ("staff", "Delegated staff", STAFF),
    ("lab_director", "Lab director", (LAB_DIRECTOR,)),
)
GROUP_OF = {role: group for group, _, roles in GROUPS for role in roles}
PILLS = {
    "cv": ("CV", "doc:cv", "holds"),
    "license": ("Medical license", "doc:medical_license", "holds"),
    "fd": ("Financial disclosure", "doc:financial_disclosure", "holds"),
    "gcp": ("GCP certificate", "doc:gcp_certificate", "holds"),
    "training": ("Training record", None, "trained"),
    "delegation": ("Delegation entry", None, "delegated"),
    "proflic": ("Professional license", None, "holds"),
}
GROUP_PILLS = {
    "investigators": ("cv", "license", "fd", "gcp", "training", "delegation"),
    "staff": ("gcp", "training", "delegation", "proflic"),
    "lab_director": ("cv",),
}
SPINE = {
    "pv": (2, "Protocol version"),
    "consent": (2, "Consent version"),
    "ib": (2, "IB edition"),
    "task": (2, "Delegable tasks"),
    "study": (3, "Study"),
    "irba": (3, "IRB action"),
    "f1572": (3, "Form FDA 1572"),
    "sigpage": (3, "Signature page"),
    "site": (4, "Site"),
    "irb": (4, "IRB"),
    "lab": (4, "Laboratory"),
    "asset": (4, "Equipment"),
    "labcert": (5, "Lab certificate"),
    "ranges": (5, "Normal ranges"),
    "cal": (5, "Calibration record"),
    "inv": (5, "Inventory"),
}
DOC_KEYS = {"sigpage", "labcert", "ranges", "cal", "inv"}
CLASS_KEY = {
    "Study": "study",
    "Site": "site",
    "Irb": "irb",
    "Lab": "lab",
    "Asset": "asset",
    "ProtocolVersion": "pv",
    "ConsentVersion": "consent",
    "IbEdition": "ib",
    "IrbAction": "irba",
    "doc:form_1572": "f1572",
    "doc:protocol_signature_page": "sigpage",
    "doc:lab_certificate": "labcert",
    "doc:lab_normal_ranges": "ranges",
    "doc:equipment_calibration": "cal",
    "doc:equipment_inventory": "inv",
}
MANDATORY = ("study", "pv", "irba", "f1572", "ib", "task")
SPINE_EDGES = (
    ("pv>study", "governs"),
    ("consent>study", "governs"),
    ("ib>study", "governs"),
    ("irba>pv", "approves"),
    ("irba>consent", "approves"),
    ("irba>irb", "issued_by"),
    ("sigpage>pv", "signs"),
    ("site>study", "conducts"),
    ("f1572>irb", "lists"),
    ("f1572>lab", "lists"),
    ("labcert>lab", "certifies"),
    ("ranges>lab", "ranges_for"),
    ("cal>asset", "calibrates"),
    ("inv>asset", "inventories"),
)

ATTACH = {
    **{f"cv.{k}": ("pill", "cv", "l") for k in ("missing", "unsigned", "stale")},
    **{f"license.{k}": ("pill", "license", "l") for k in ("missing", "state_mismatch", "expired")},
    "financial_disclosure.missing": ("pill", "fd", "l"),
    "training.gcp_missing": ("pill", "gcp", "l"),
    "training.gcp_expired": ("pill", "gcp", "l"),
    "training.protocol_missing": ("pill", "training", "r"),
    "training.protocol_version_outdated": ("pill", "training", "r"),
    "training.after_delegation_start": ("pill", "delegation", "l"),
    "delegation.pi_authorization_missing": ("pill", "delegation", "l"),
    "delegation.authorized_after_start": ("pill", "delegation", "l"),
    "delegation.task_outside_role": ("pill", "delegation", "r"),
    "planned.log_resignature": ("pill", "delegation", "l"),
    "planned.licensed_task_license": ("pill", "proflic", "l"),
    "planned.lab_director_qualification": ("pill", "cv", "l"),
    "form1572.subinvestigator_not_listed": ("card",),
    "planned.investigator_tasks_on_1572": ("card",),
    "identity.staff_name_mismatch": ("card",),
    "planned.lab_director_signature": ("card",),
    "protocol.missing": ("node", "pv"),
    "document.version_missing": ("node", "pv"),
    "protocol.signature_missing": ("edge", "sigpage>pv"),
    "pi.identity_mismatch": ("node", "study"),
    "delegation.log_missing": ("node", "task"),
    "irb.approval_missing": ("node", "irba"),
    "irb.site_mismatch": ("node", "irba"),
    "irb.protocol_version_not_approved": ("edge", "irba>pv"),
    "irb.approval_expired": ("edge", "irba>pv"),
    "training.before_irb_approval": ("edge", "irba>pv"),
    "irb.consent_version_not_approved": ("edge", "irba>consent"),
    "form1572.missing": ("node", "f1572"),
    "form1572.unsigned": ("node", "f1572"),
    "form1572.signer_mismatch": ("node", "f1572"),
    "form1572.protocol_mismatch": ("node", "f1572"),
    "form1572.irb_mismatch": ("edge", "f1572>irb"),
    "form1572.lab_not_listed": ("edge", "f1572>lab"),
    "lab.identity_mismatch": ("edge", "f1572>lab"),
    "ib.missing": ("node", "ib"),
    "lab.certificate_missing": ("node", "lab"),
    "lab.certificate_expired": ("edge", "labcert>lab"),
    "lab.normal_ranges_missing": ("node", "lab"),
    "lab.normal_ranges_wrong_lab": ("edge", "ranges>lab"),
    "planned.ranges_not_superseded": ("edge", "ranges>lab"),
    "equipment.calibration_missing": ("node", "asset"),
    "equipment.calibration_overdue": ("edge", "cal>asset"),
    "equipment.id_mismatch": ("edge", "inv>asset"),
}
SHORT = {
    "cv.missing": "on file",
    "cv.unsigned": "signed and dated",
    "cv.stale": "signed within 24 mo",
    "license.missing": "on file",
    "license.state_mismatch": "state = site state",
    "license.expired": "valid thru activation +90d",
    "financial_disclosure.missing": "on file (1572 listed)",
    "training.gcp_missing": "on file",
    "training.gcp_expired": "within 36 mo, +90d warn",
    "training.protocol_missing": "recorded",
    "training.protocol_version_outdated": "version in force",
    "training.after_delegation_start": "trained ≤ start",
    "delegation.pi_authorization_missing": "PI authorized",
    "delegation.authorized_after_start": "PI authorized ≤ start",
    "delegation.task_outside_role": "D/E: investigators only",
    "form1572.subinvestigator_not_listed": "listed on 1572 §6",
    "planned.investigator_tasks_on_1572": "D/E tasks on the 1572",
    "planned.licensed_task_license": "professional license valid",
    "planned.log_resignature": "annual re-signature",
    "identity.staff_name_mismatch": "same person across docs",
    "planned.lab_director_qualification": "CV on file",
    "planned.lab_director_signature": "signs the lab certificate",
    "protocol.missing": "protocol on file",
    "protocol.signature_missing": "PI signed current version",
    "pi.identity_mismatch": "same PI on every record",
    "irb.approval_missing": "IRB letter exists",
    "irb.protocol_version_not_approved": "approves version in force",
    "irb.approval_expired": "covers activation +90d",
    "irb.site_mismatch": "names this site",
    "training.before_irb_approval": "training on or after approval",
    "document.version_missing": "document control",
    "irb.consent_version_not_approved": "approved consent version",
    "form1572.missing": "on file",
    "form1572.unsigned": "signed and dated",
    "form1572.irb_mismatch": "names the approving IRB",
    "form1572.lab_not_listed": "lists protocol labs §4",
    "form1572.signer_mismatch": "signed by the PI",
    "form1572.protocol_mismatch": "matches the protocol",
    "ib.missing": "IB on file",
    "delegation.log_missing": "delegation log exists",
    "lab.certificate_missing": "CLIA/CAP certificate",
    "lab.certificate_expired": "valid thru activation +90d",
    "lab.normal_ranges_missing": "normal ranges on file",
    "lab.identity_mismatch": "name matches certificate",
    "lab.normal_ranges_wrong_lab": "ranges for a lab in use",
    "planned.ranges_not_superseded": "current revision",
    "equipment.calibration_missing": "calibration per kind",
    "equipment.calibration_overdue": "due ≥ activation +90d",
    "equipment.id_mismatch": "id matches inventory",
}
EVENT_KINDS = {
    "license": ["license_expiry"],
    "training.gcp": ["gcp_expiry"],
    "training.after_delegation_start": ["training", "delegation_start"],
    "delegation.authorized_after_start": ["authorized", "delegation_start"],
    "irb.approval": ["approval", "approval_expiry"],
    "lab.certificate": ["lab_cert_expiry"],
    "equipment.calibration": ["calibration_due"],
}


def event_kinds(checks: list[str]) -> list[str]:
    return sorted({k for c in checks for prefix, kinds in EVENT_KINDS.items() if c.startswith(prefix) for k in kinds})


def doc_label(path: str) -> str:
    return PurePosixPath(path).stem


class Board:
    def __init__(self, mode: str, profile: ProfileId) -> None:
        self.mode = mode
        self.profile = profile
        self.items = catalog(profile)
        self.sections: list[dict] = []
        self.nodes: dict[str, dict] = {}
        self.edges: dict[str, dict] = {}
        self.chips: list[dict] = []
        self.verdicts: Verdicts | None = None

    def node(self, id: str, kind: str, key: str, col: int, label: str, **extra) -> dict:
        node = {"id": id, "kind": kind, "key": key, "col": col, "label": label, "state": "ok", **extra}
        self.nodes[id] = node
        return node

    def edge(self, src: str, dst: str, rel: str, etype: str, **extra) -> dict:
        edge = {"id": f"{src}>{dst}", "src": src, "dst": dst, "rel": rel, "etype": etype, **extra}
        self.edges[edge["id"]] = edge
        return edge

    def pills(self, block: str, cards: list[str], keys, labels=None) -> list[str]:
        ids = []
        for key in keys:
            label, _, rel = PILLS[key]
            pill = self.node(f"{block}/{key}", "pill", key, 1, label, block=block)
            ids.append(pill["id"])
            for card in cards:
                self.edge(card, pill["id"], rel, f"card>{key}", bus=True)
        if "training" in keys and "delegation" in keys:
            self.edge(f"{block}/training", f"{block}/delegation", "before", "training>delegation", arc=True)
        return ids

    def spine_edges(self, only: set[str] | None = None) -> None:
        for etype, rel in SPINE_EDGES:
            a, b = etype.split(">")
            for x in self.of(a):
                for y in self.of(b):
                    if only is None or etype in only:
                        self.edge(x["id"], y["id"], rel, etype)

    def of(self, key: str) -> list[dict]:
        return [n for n in self.nodes.values() if n["key"] == key]

    def attach(self) -> None:
        pills_of = {n["id"]: n for n in self.nodes.values() if n["kind"] == "pill"}
        for entry in self.items["requirements"]:
            where = ATTACH.get(entry["id"])
            if not where:
                continue
            for anchor in self.anchors(entry, where, pills_of):
                self.chips.append(self.chip(entry, anchor))
        if self.verdicts:
            self.settle()

    def anchors(self, entry: dict, where: tuple, pills_of: dict) -> list[dict]:
        roles = set(entry["applies_to"]) if isinstance(entry["applies_to"], list) else set()
        out = []
        if where[0] == "pill":
            _, key, side = where
            for pill in pills_of.values():
                if pill["key"] != key:
                    continue
                cards = [e["src"] for e in self.edges.values() if e["dst"] == pill["id"] and e.get("bus")]
                held = [c for c in cards if roles & set(self.nodes[c]["roles"])]
                if not held:
                    continue
                if side == "l":
                    edges = [e["id"] for e in self.edges.values() if e["dst"] == pill["id"] and e.get("bus")]
                else:
                    edges = [e["id"] for e in self.edges.values() if e["src"] == pill["id"] and not e.get("arc")]
                related = [e["dst"] if e["src"] == pill["id"] else e["src"] for e in map(self.edges.get, edges)]
                if entry["id"] == "training.after_delegation_start":
                    edges, related = (
                        [f"{pill['block']}/training>{pill['block']}/delegation"],
                        [f"{pill['block']}/training"],
                    )
                out.append(
                    {
                        "kind": "pill",
                        "id": pill["id"],
                        "side": side,
                        "edges": edges,
                        "nodes": [pill["id"], *related, *held],
                        "subjects": held,
                        "fallback": held[0],
                        "evidence": set(),
                    }
                )
        elif where[0] == "card":
            for card in (n for n in self.nodes.values() if n["kind"] == "card" and roles & set(n["roles"])):
                out.append(
                    {
                        "kind": "node",
                        "id": card["id"],
                        "side": None,
                        "edges": [],
                        "nodes": [card["id"]],
                        "subjects": [card["id"]],
                        "fallback": card["id"],
                        "evidence": set(),
                    }
                )
        elif where[0] == "node":
            for node in self.of(where[1]):
                out.append(
                    {
                        "kind": "node",
                        "id": node["id"],
                        "side": None,
                        "edges": [],
                        "nodes": [node["id"]],
                        "subjects": self.subjects([node["id"]]),
                        "fallback": node["id"],
                        "evidence": set(node.get("paths", [])),
                    }
                )
        else:
            for edge in (e for e in self.edges.values() if e["etype"] == where[1]):
                ends = [self.nodes[edge["src"]], self.nodes[edge["dst"]]]
                keep = next((n for n in reversed(ends) if n["key"] not in DOC_KEYS), ends[-1])
                out.append(
                    {
                        "kind": "edge",
                        "id": edge["id"],
                        "side": None,
                        "edges": [edge["id"]],
                        "nodes": [n["id"] for n in ends],
                        "subjects": self.subjects([n["id"] for n in ends]),
                        "fallback": keep["id"],
                        "evidence": set(edge.get("paths", [])),
                    }
                )
        return out

    def subjects(self, ids: list[str]) -> list[str]:
        graph_ids = [i for i in ids if i.startswith(("lab:", "equipment:"))]
        return graph_ids or ["study"]

    def chip(self, entry: dict, anchor: dict) -> dict:
        checks = entry["checks"]
        planned = entry["status"] == "planned"
        chip = {
            "id": f"{entry['id']}@{anchor['id']}",
            "req": entry["id"],
            "label": SHORT[entry["id"]],
            "statement": entry["statement"],
            "window": entry["window_text"],
            "condition": entry["condition"],
            "tier": entry["tier"],
            "gate": entry["gate"],
            "source": entry["source"],
            "checks": checks,
            "documents": entry["evidence"],
            "ind_only": entry["ind_only"],
            "applicable": entry["applicable"],
            "planned": planned,
            "anchor": {k: anchor[k] for k in ("kind", "id", "side", "fallback")},
            "edges": anchor["edges"],
            "nodes": anchor["nodes"],
            "events": {"kinds": event_kinds(checks), "nodes": anchor["nodes"]},
            "_subjects": anchor["subjects"],
            "_evidence": anchor["evidence"],
        }
        return chip

    def settle(self) -> None:
        verdicts = self.verdicts
        by_req: dict[str, list[dict]] = {}
        for chip in self.chips:
            by_req.setdefault(chip["req"], []).append(chip)
        for chips in by_req.values():
            checks = chips[0]["checks"]
            found = [
                [f for c in checks for t in chip["_subjects"] for f in verdicts.bad.get((c, t), [])] for chip in chips
            ]
            local = [
                [f for f in fs if not chip["_evidence"] or chip["_evidence"] & set(f["evidence"])]
                for fs, chip in zip(found, chips, strict=True)
            ]
            if not any(local) and any(found):
                local = found
            for chip, fs in zip(chips, local, strict=True):
                ok = any((c, t) in verdicts.ok for c in checks for t in chip["_subjects"])
                chip["findings"] = [
                    {"check": f["check"], "message": f["message"], "documents": [doc_label(p) for p in f["evidence"]]}
                    for f in fs
                ]
                chip["status"] = (
                    "na"
                    if not chip["applicable"]
                    else "planned"
                    if chip["planned"]
                    else "violated"
                    if fs
                    else "satisfied"
                    if ok or not checks
                    else "na"
                )

    def payload(self, extra: dict) -> dict:
        chips = [{k: v for k, v in c.items() if not k.startswith("_")} for c in self.chips]
        if self.mode == "schema":
            for c in chips:
                c["status"] = "planned" if c["planned"] else "schema" if c["applicable"] else "na"
        return {
            "mode": self.mode,
            "sections": self.sections,
            "nodes": list(self.nodes.values()),
            "edges": list(self.edges.values()),
            "chips": chips,
            "counts": self.items["counts"],
            "defaults": self.items["defaults"],
            "rules": rule_code(self.profile),
            **extra,
        }


class Verdicts:
    def __init__(self, graph: dict) -> None:
        self.bad: dict[tuple[str, str], list[dict]] = {}
        self.ok: set[tuple[str, str]] = set()
        for e in graph["edges"]:
            if not e["source"].startswith("req:"):
                continue
            check = e["source"].removeprefix("req:")
            if e["rel"] == "satisfied_for":
                self.ok.add((check, e["target"]))
            elif e["rel"] == "violated_by":
                paths = [p for group in e["evidence"] for p in (group if isinstance(group, list) else [group])]
                self.bad.setdefault((check, e["target"]), []).append(
                    {"check": check, "message": e["attrs"].get("message", ""), "evidence": paths}
                )


def rule_code(profile: ProfileId) -> dict[str, list[str]]:
    code: dict[str, list[str]] = {}
    for rule in PROFILES[profile].rules:
        code.setdefault(rule.check, []).append(rule_text(rule))
    return code


def role_text(slot: dict) -> str:
    return f"1572: {slot['on_1572']} · {slot['tasks']}"


def site_schema(profile: ProfileId) -> dict:
    board = Board("schema", profile)
    slots = {s["id"]: s for s in board.items["slots"]}
    for group, label, roles in GROUPS:
        cards = []
        for role in roles:
            slot = slots[role]
            card = board.node(
                f"role:{role}",
                "card",
                "card",
                0,
                slot["label"],
                roles=[role],
                badge=slot["cardinality"],
                sub=role_text(slot),
                note=slot["note"],
                planned=not slot["generated"],
            )
            cards.append(card["id"])
        pills = board.pills(f"blk:{group}", cards, GROUP_PILLS[group])
        if group == "staff":
            board.nodes[f"blk:{group}/proflic"]["state"] = "planned"
            board.nodes[f"blk:{group}/proflic"]["sub"] = "nurse, pharmacist"
        board.sections.append(
            {"id": group, "label": label, "blocks": [{"id": f"blk:{group}", "cards": cards, "pills": pills}]}
        )
    for key, (col, label) in SPINE.items():
        board.node(key, "spine", key, col, label, doc=key in DOC_KEYS)
    board.nodes["task"]["label"] = "Delegable tasks"
    board.spine_edges()
    for block in (f"blk:{g}" for g in ("investigators", "staff")):
        board.edge(f"{block}/training", "pv", "trained_on", "training>pv")
        board.edge(f"{block}/delegation", "task", "delegated", "delegation>task")
    board.attach()
    return board.payload({"profile": profile.value, "slots": board.items["slots"]})


def build_pill(board: Board, graph: dict, nodes: dict, out: dict, person: dict, key: str, block: str) -> None:
    label, doc_class, _ = PILLS[key]
    pill = board.nodes[f"{block}/{key}"]
    edges = out.get(person["id"], [])
    paths: list[str] = []
    if doc_class:
        held = [e for e in edges if e["rel"] == "holds" and nodes[e["target"]]["class"] == doc_class]
        docs = [nodes[e["target"]] for e in held]
        paths = [d["attrs"]["path"] for d in docs if "path" in d["attrs"]]
        if held:
            a = held[0]["attrs"]
            parts = [a.get("state"), f"exp {a['expires']}" if a.get("expires") else None, a.get("completed")]
            pill["sub"] = " · ".join(str(p) for p in parts if p) or "on file"
    elif key == "training":
        held = [e for e in edges if e["rel"] == "trained_on"]
        paths = [p for e in held for p in e["evidence"]]
        if held:
            first = min(e["attrs"]["date"] for e in held if "date" in e["attrs"])
            pill["sub"] = f"{len(held)} record{'s' if len(held) > 1 else ''} · first {first}"
    elif key == "delegation":
        held = [e for e in edges if e["rel"] == "delegated"]
        paths = [p for e in held for p in e["evidence"]]
        if held:
            starts = [e["attrs"]["start"] for e in held if "start" in e["attrs"]]
            pill["sub"] = f"{len(held)} tasks" + (f" · from {min(starts)}" if starts else "")
    else:
        held = []
    pill["paths"] = sorted(set(paths))
    if not held:
        pill["state"] = "planned" if key == "proflic" else "missing"
        pill["sub"] = "planned" if key == "proflic" else "not on file"


def site_binder(graph: dict, profile: ProfileId) -> dict:
    board = Board("binder", profile)
    board.verdicts = Verdicts(graph)
    nodes = {n["id"]: n for n in graph["nodes"]}
    out: dict[str, list[dict]] = {}
    for e in graph["edges"]:
        out.setdefault(e["source"], []).append(e)
    people: dict[str, list[dict]] = {}
    for n in nodes.values():
        if n["class"] == "Person":
            people.setdefault(n["attrs"].get("role") or "other", []).append(n)
    for slot in board.items["slots"]:
        members = sorted(people.pop(slot["id"], []), key=lambda p: p["label"])
        blocks = [add_person(board, graph, nodes, out, p, slot, GROUP_OF[slot["id"]]) for p in members]
        state = (
            "empty"
            if len(members) < slot["minimum"]
            else "extra"
            if slot["maximum"] and len(members) > slot["maximum"]
            else "ok"
        )
        board.sections.append(
            {
                "id": slot["id"],
                "label": slot["label"],
                "badge": slot["cardinality"],
                "count": len(members),
                "state": state,
                "note": slot["note"] or role_text(slot),
                "blocks": blocks,
                "generated": slot["generated"],
            }
        )
    others = [p for ps in people.values() for p in ps]
    if others:
        slot = {"id": "other", "label": "No role slot", "cardinality": "", "on_1572": "", "tasks": "", "note": ""}
        board.sections.append(
            {
                "id": "other",
                "label": "Other people",
                "badge": "",
                "count": len(others),
                "state": "ok",
                "note": "named in the binder without a role slot",
                "blocks": [add_person(board, graph, nodes, out, p, slot, "staff") for p in others],
                "generated": True,
            }
        )
    spine(board, graph, nodes, out)
    board.attach()
    return board.payload(
        {
            "profile": graph["profile"],
            "context": graph["context"],
            "events": graph["events"],
            "intervals": graph.get("intervals", []),
            "records": graph.get("records", []),
        }
    )


def add_person(board: Board, graph: dict, nodes: dict, out: dict, person: dict, slot: dict, group: str) -> dict:
    block = f"blk:{person['id']}"
    roles = person["attrs"].get("roles") or list(STAFF)
    card = board.node(
        person["id"],
        "card",
        "card",
        0,
        person["label"],
        roles=list(roles),
        sub=slot["label"] if slot["id"] != "other" else "no role slot",
    )
    keys = [k for k in GROUP_PILLS[group] if k != "proflic" or slot["id"] in ("nurse", "pharmacist")]
    pills = board.pills(block, [card["id"]], keys)
    for key in keys:
        build_pill(board, graph, nodes, out, person, key, block)
    return {"id": block, "cards": [card["id"]], "pills": pills}


def spine(board: Board, graph: dict, nodes: dict, out: dict) -> None:
    kinds = {e["source"]: e["target"] for e in graph["edges"] if e["rel"] == "instance_of"}
    covered = set(kinds.values())
    for n in graph["nodes"]:
        key = CLASS_KEY.get(n["class"])
        if not key or (n["class"] == "Asset" and n["id"] in covered):
            continue
        a = n["attrs"]
        sub = {
            "pv": a.get("version_date"),
            "consent": a.get("version_date"),
            "ib": a.get("edition_date"),
            "irba": " · ".join(
                str(x)
                for x in (
                    a.get("approval_date") or a.get("letter_date"),
                    f"exp {a['expires']}" if a.get("sets_period") and a.get("expires") else None,
                )
                if x
            ),
            "site": a.get("state"),
            "asset": a.get("kind"),
            "labcert": f"exp {a['expires']}" if a.get("expires") else None,
        }.get(key)
        label = n["label"]
        if key in DOC_KEYS | {"f1572"}:
            sub, label = " · ".join(filter(None, [sub, label])), SPINE[key][1]
        if key == "site":
            sub, label = " · ".join(filter(None, [label, a.get("state")])), "Site"
        if key == "asset" and n["id"] in kinds:
            label = f"{label} ({nodes[kinds[n['id']]]['attrs'].get('kind')})"
        paths = (
            [a["path"]]
            if "path" in a
            else [
                doc["attrs"]["path"]
                for e in out.get(n["id"], [])
                if e["rel"] == "asserted_by"
                for doc in [nodes[e["target"]]]
                if "path" in doc["attrs"]
            ]
        )
        node = board.node(
            n["id"], "spine", key, SPINE[key][0], label, sub=sub, doc=key in DOC_KEYS, paths=paths, attrs=a
        )
        if a.get("on_file") is False or a.get("required"):
            node["state"] = "missing"
            node["sub"] = "required, no record" if a.get("required") else "not on file"
    tasks = sum(1 for n in nodes.values() if n["class"] == "Task")
    board.node("task", "spine", "task", 2, "Delegable tasks", sub=f"{tasks} in use" if tasks else None, paths=[])
    for key in MANDATORY:
        if not board.of(key):
            board.node(
                f"missing:{key}",
                "spine",
                key,
                SPINE[key][0],
                SPINE[key][1],
                state="missing",
                sub="not on file",
                doc=False,
                paths=[],
            )
    for e in graph["edges"]:
        s, t = e["source"], e["target"]
        ks, kt = (board.nodes[x]["key"] if x in board.nodes else None for x in (s, t))
        if e["rel"] == "asserted_by" and kt == "sigpage" and ks == "pv":
            board.edge(t, s, "signs", "sigpage>pv", paths=e["evidence"])
        elif (
            e["rel"]
            in {
                "governs",
                "approves",
                "issued_by",
                "conducts",
                "lists",
                "certifies",
                "ranges_for",
                "calibrates",
                "inventories",
            }
            and ks
            and kt
        ):
            board.edge(s, t, e["rel"], f"{ks}>{kt}", paths=sorted(set(e["evidence"])))
    for e in graph["edges"]:
        if e["rel"] == "acknowledges":
            board.edge(e["source"], e["target"], "acknowledges", "irba>pv:ack", paths=e["evidence"])
    for form in board.of("f1572"):
        for target in board.of("lab") + board.of("irb"):
            if f"{form['id']}>{target['id']}" not in board.edges and form["state"] == "ok":
                board.edge(form["id"], target["id"], "lists", f"f1572>{target['key']}", absent=True, paths=[])
    for section in board.sections:
        for b in section["blocks"]:
            person = b["cards"][0]
            for e in out.get(person, []):
                if e["rel"] == "trained_on" and e["target"] in board.nodes:
                    board.edge(
                        f"{b['id']}/training", e["target"], "trained_on", "training>pv", label=e["attrs"].get("date")
                    )
            if any(e["rel"] == "delegated" for e in out.get(person, [])):
                board.edge(f"{b['id']}/delegation", "task", "delegated", "delegation>task")
