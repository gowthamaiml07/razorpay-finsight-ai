from importlib import import_module
from pathlib import Path
from typing import get_args

from app.core.version import APP_VERSION

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
MIGRATION = BACKEND / "alembic" / "versions" / "e6b1c2d3f4a5_phase14_alerts_anomaly_intelligence.py"
SYNTHETIC_NOTICE = (
    "Synthetic financial data. Alerts and anomaly detections are deterministic demonstrations "
    "for review and are not confirmed fraud, financial loss or compliance findings."
)


def test_phase14_version_and_pinned_requirement():
    assert APP_VERSION.startswith("1.0.0-phase")
    requirements = (BACKEND / "requirements.txt").read_text(encoding="utf-8")
    assert "scikit-learn==1.9.1" in requirements


def test_phase14_migration_is_non_destructive_and_linked_to_previous_head():
    source = MIGRATION.read_text(encoding="utf-8")
    assert 'revision: str = "e6b1c2d3f4a5"' in source
    assert 'down_revision: str | Sequence[str] | None = "d4c8b7f6a2e9"' in source
    assert "op.add_column(\"alerts\"" in source
    assert "op.create_table(" in source
    assert "op.drop_table(\"alerts\")" not in source
    assert "op.drop_table(\"transactions\")" not in source
    assert "op.drop_table(\"settlements\")" not in source
    assert "op.drop_table(\"invoices\")" not in source


def test_phase14_modules_expose_expected_constants():
    alert_rules = import_module("app.services.alert_rules")
    alert_ml = import_module("app.services.alert_ml")
    events = import_module("app.schemas.events")
    alerts_api = import_module("app.api.v1.alerts")
    anomalies_api = import_module("app.api.v1.anomalies")

    assert alert_rules.RULE_VERSION == "phase14-v1"
    assert alert_rules.MODEL_VERSION == "phase14-iforest-v1"
    assert alert_rules.SYNTHETIC_NOTICE == SYNTHETIC_NOTICE
    assert len(alert_rules.DEFAULT_RULES) == 12
    assert alert_ml.MODEL_VERSION == "phase14-iforest-v1"
    assert alerts_api.router.prefix == "/alerts"
    assert anomalies_api.router.prefix == "/anomalies"
    event_values = set(get_args(events.EventType))
    assert {
        "alert.created",
        "alert.updated",
        "alert.acknowledged",
        "alert.resolved",
        "alert.dismissed",
        "alert.reopened",
        "alert.note_added",
        "rule.updated",
        "detection.completed",
        "notification.updated",
    }.issubset(event_values)
