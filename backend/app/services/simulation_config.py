from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import tenant_context
from app.core.config import settings
from app.core.enums import PaymentMethod
from app.core.errors import APIError
from app.models import SimulationConfiguration, SimulationRun, SimulationState, Transaction
from app.models.common import new_id
from app.services.financial import EventService, utcnow

SYNTHETIC_NOTICE = (
    "Synthetic financial data. Settings and simulation controls are local demonstrations "
    "and do not create real payments, refunds, settlements, tax filings or external notifications."
)

DEFAULT_SIMULATION_CONFIG: dict[str, Any] = {
    "speed": 1,
    "min_amount_paise": 15_000,
    "max_amount_paise": 950_000,
    "payment_success_bps": 9200,
    "payment_failure_bps": 800,
    "payment_pending_bps": 0,
    "payment_methods": [
        {"method": PaymentMethod.UPI.value, "target_bps": 4200},
        {"method": PaymentMethod.CREDIT_CARD.value, "target_bps": 2000},
        {"method": PaymentMethod.DEBIT_CARD.value, "target_bps": 1400},
        {"method": PaymentMethod.NET_BANKING.value, "target_bps": 1400},
        {"method": PaymentMethod.WALLET.value, "target_bps": 1000},
    ],
    "settlement_batch_size": 5,
    "settlement_delay_seconds": 8,
    "settlement_discrepancy_bps": 0,
    "refund_probability_bps": 1400,
    "full_refund_bps": 2000,
    "partial_refund_min_bps": 500,
    "partial_refund_max_bps": 2500,
    "refund_failure_bps": 500,
    "invoice_probability_bps": 2000,
    "invoice_due_days": 15,
    "invoice_paid_bps": 7500,
    "invoice_overdue_bps": 1500,
    "tax_rates_bps": [1800],
    "max_queued_operations": 200,
}

INTERVAL_BY_SPEED = {1: 5500, 2: 2750, 5: 1100}
OUTCOME_KEYS = ("payment_success_bps", "payment_failure_bps", "payment_pending_bps")
METHOD_KEYS = {"method", "target_bps"}


def _clone(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _clone(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_clone(item) for item in value]
    return value


def get_row(db: Session, create: bool = True) -> SimulationConfiguration | None:
    row = db.scalar(
        select(SimulationConfiguration).where(
            SimulationConfiguration.merchant_id == tenant_context.get_merchant_id()
        )
    )
    if row is None and create:
        row = SimulationConfiguration(
            id=new_id(),
            merchant_id=tenant_context.get_merchant_id(),
            config=_clone(DEFAULT_SIMULATION_CONFIG),
            version=1,
        )
        db.add(row)
        db.flush()
    return row


def raw_config(db: Session) -> dict[str, Any]:
    row = get_row(db)
    config = _clone(DEFAULT_SIMULATION_CONFIG)
    if row is not None:
        for key, value in (row.config or {}).items():
            config[key] = _clone(value)
    return config


def _observed_methods(db: Session, config: dict[str, Any]) -> list[dict[str, Any]]:
    rows = db.execute(
        select(Transaction.payment_method, func.count(Transaction.id)).where(
            Transaction.merchant_id == tenant_context.get_merchant_id()
        ).group_by(Transaction.payment_method)
    ).all()
    counts = {str(method): int(count or 0) for method, count in rows}
    total = sum(counts.values())
    targets = {str(item["method"]): int(item["target_bps"]) for item in config["payment_methods"]}
    observed: list[dict[str, Any]] = []
    for method, target in targets.items():
        count = counts.get(method, 0)
        observed_bps = (count * 10_000) // total if total else 0
        observed.append(
            {
                "method": method,
                "count": count,
                "observed_bps": observed_bps,
                "difference_bps": observed_bps - target,
            }
        )
    return observed


def get_config(db: Session) -> dict[str, Any]:
    row = get_row(db)
    config = raw_config(db)
    payload = dict(config)
    payload["observed_payment_methods"] = _observed_methods(db, config)
    payload["updated_at"] = row.updated_at if row is not None else utcnow()
    payload["data_mode"] = "synthetic"
    payload["version"] = int(row.version) if row is not None else 1
    payload["synthetic_data_notice"] = SYNTHETIC_NOTICE
    db.commit()
    return payload


def validate_patch(current: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    merged = dict(current)
    for key, value in patch.items():
        if key == "expected_version":
            continue
        merged[key] = _clone(value)

    if int(merged["min_amount_paise"]) > int(merged["max_amount_paise"]):
        raise APIError(422, "invalid_amount_range", "min_amount_paise must not exceed max_amount_paise.")
    if sum(int(merged[key]) for key in OUTCOME_KEYS) != 10_000:
        raise APIError(422, "invalid_payment_outcomes", "Payment outcome basis points must sum to 10000.")
    methods = merged["payment_methods"]
    if not isinstance(methods, list) or not methods:
        raise APIError(422, "invalid_payment_methods", "At least one payment method is required.")
    seen: set[str] = set()
    for item in methods:
        if not isinstance(item, dict) or set(item) != METHOD_KEYS:
            raise APIError(422, "invalid_payment_methods", "Each payment method requires method and target_bps.")
        method = str(item["method"])
        if method not in {value.value for value in PaymentMethod} or method in seen:
            raise APIError(422, "invalid_payment_methods", "Payment methods must be unique supported methods.")
        seen.add(method)
        if not 0 <= int(item["target_bps"]) <= 10_000:
            raise APIError(422, "invalid_payment_methods", "Payment method target_bps must be between 0 and 10000.")
    if sum(int(item["target_bps"]) for item in methods) != 10_000:
        raise APIError(422, "invalid_payment_methods", "Payment method target_bps must sum to 10000.")
    if int(merged["partial_refund_min_bps"]) > int(merged["partial_refund_max_bps"]):
        raise APIError(422, "invalid_refund_range", "Partial refund bounds are inverted.")
    if int(merged["invoice_paid_bps"]) + int(merged["invoice_overdue_bps"]) > 10_000:
        raise APIError(422, "invalid_invoice_outcomes", "Paid and overdue basis points must not exceed 10000.")
    if int(merged["speed"]) not in INTERVAL_BY_SPEED:
        raise APIError(422, "invalid_speed", "speed must be 1, 2 or 5.")
    if not 20 <= int(merged["max_queued_operations"]) <= 2000:
        raise APIError(422, "invalid_queue_limit", "max_queued_operations must be between 20 and 2000.")
    return merged


def _record_event(db: Session, before: dict[str, Any], after: dict[str, Any], version: int) -> None:
    changed = [key for key in after if before.get(key) != after.get(key)]
    EventService().record(
        db,
        "simulation.config_updated",
        "simulation_configuration",
        {
            "version": version,
            "changed_fields": changed,
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        },
    )


def _sync_speed(db: Session, speed: int) -> None:
    state = db.scalar(select(SimulationState).where(SimulationState.merchant_id == tenant_context.get_merchant_id()))
    if state is None:
        return
    state.speed_multiplier = speed
    state.event_interval_ms = INTERVAL_BY_SPEED[speed]
    if state.active_run_id:
        run = db.get(SimulationRun, state.active_run_id)
        if run is not None and run.merchant_id == tenant_context.get_merchant_id():
            run.speed_multiplier = speed


def apply_patch(
    db: Session,
    patch: dict[str, Any],
    *,
    expected_version: int | None = None,
    actor: str = "local_demo",
    source: str = "simulation_api",
    publish: bool = True,
) -> dict[str, Any]:
    row = get_row(db)
    if row is None:
        raise APIError(404, "simulation_config_unavailable", "Simulation configuration is unavailable.")
    if expected_version is not None and int(row.version) != int(expected_version):
        raise APIError(
            409,
            "configuration_version_conflict",
            "The simulation configuration changed since it was loaded.",
            {"expected_version": int(expected_version), "current_version": int(row.version)},
        )
    before = raw_config(db)
    validated = validate_patch(before, patch)
    changed = {key: value for key, value in validated.items() if before.get(key) != value}
    if not changed:
        db.commit()
        return {
            **validated,
            "version": int(row.version),
            "updated_at": row.updated_at,
            "data_mode": "synthetic",
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }
    row.config = validated
    row.version = int(row.version) + 1
    row.updated_at = utcnow()
    if "speed" in changed:
        _sync_speed(db, int(validated["speed"]))
    from app.services.settings import record_audit_events

    record_audit_events(
        db,
        category="simulation_config",
        before=before,
        after=validated,
        version=int(row.version),
        source=source,
        actor=actor,
    )
    if publish:
        _record_event(db, before, validated, int(row.version))
    db.commit()
    return {
        **validated,
        "version": int(row.version),
        "updated_at": row.updated_at,
        "data_mode": "synthetic",
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }


def restore_snapshot(db: Session, snapshot: dict[str, Any], *, version: int | None = None) -> dict[str, Any]:
    row = get_row(db)
    if row is None:
        raise APIError(404, "simulation_config_unavailable", "Simulation configuration is unavailable.")
    before = raw_config(db)
    restored = _clone(snapshot or DEFAULT_SIMULATION_CONFIG)
    for key, value in DEFAULT_SIMULATION_CONFIG.items():
        restored.setdefault(key, _clone(value))
    validated = validate_patch(before, restored)
    if validated == before:
        db.commit()
        return {
            **validated,
            "version": int(row.version),
            "updated_at": row.updated_at,
            "data_mode": "synthetic",
            "synthetic_data_notice": SYNTHETIC_NOTICE,
        }
    row.config = validated
    row.version = int(row.version) + 1
    row.updated_at = utcnow()
    _sync_speed(db, int(validated["speed"]))
    from app.services.settings import record_audit_events

    record_audit_events(
        db,
        category="simulation_config",
        before=before,
        after=validated,
        version=int(row.version),
        source="scenario_worker",
    )
    _record_event(db, before, validated, int(row.version))
    db.commit()
    return {
        **validated,
        "version": int(row.version),
        "updated_at": row.updated_at,
        "data_mode": "synthetic",
        "synthetic_data_notice": SYNTHETIC_NOTICE,
    }


def record_speed_change(db: Session, previous_speed: int, speed: int) -> None:
    row = get_row(db)
    if row is None:
        return
    before = raw_config(db)
    after = dict(before)
    after["speed"] = int(speed)
    row.config = after
    row.version = int(row.version) + 1
    row.updated_at = utcnow()
    from app.services.settings import record_audit_events

    record_audit_events(
        db,
        category="simulation_config",
        before={"speed": int(previous_speed)},
        after={"speed": int(speed)},
        version=int(row.version),
        source="simulation_api",
    )
    _record_event(db, before, after, int(row.version))
