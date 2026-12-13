"""Calibration of equipment the protocol requires."""

from collections.abc import Iterator
from datetime import date

from oracle.binder import Binder
from oracle.context import AuditContext
from oracle.documents import EquipmentCalibration, EquipmentInventory
from oracle.findings import Finding


def _asset(asset_id: str | None) -> str:
    return (asset_id or "").upper().replace(" ", "")


def check(b: Binder, ctx: AuditContext) -> Iterator[Finding]:
    if not b.protocol:
        return
    required = set(b.protocol[1].required_equipment)
    calibrations = [(d, f) for d, f in b.of(EquipmentCalibration) if f.kind in required]
    inventory = {_asset(item.asset_id) for _, inv in b.of(EquipmentInventory) for item in inv.items if item.asset_id}
    for kind in sorted(required - {f.kind for _, f in calibrations}):
        yield Finding(
            check="equipment.calibration_missing",
            subject=f"equipment:{kind}",
            message=f"Protocol requires {kind} but no calibration record was found",
            evidence=[b.protocol[0].path],
        )
    latest = {}
    for doc, cal in calibrations:
        held = latest.get(_asset(cal.asset_id))
        if held is None or (cal.calibration_date or date.min) > (held[1].calibration_date or date.min):
            latest[_asset(cal.asset_id)] = (doc, cal)
    for doc, cal in latest.values():
        subject = f"equipment:{_asset(cal.asset_id)}"
        if inventory and _asset(cal.asset_id) not in inventory:
            yield Finding(
                check="equipment.id_mismatch",
                subject=subject,
                message=f"Calibration record for asset {cal.asset_id} matches no inventoried asset",
                evidence=[doc.path, *b.paths(EquipmentInventory)],
            )
        lapse = ctx.lapse(
            cal.next_due_date,
            lapsed="equipment.calibration_overdue",
            soon="equipment.calibration_due_soon",
            subject=subject,
            what=f"Calibration of {cal.kind} {cal.asset_id}",
            evidence=[doc.path],
        )
        if lapse:
            yield lapse
