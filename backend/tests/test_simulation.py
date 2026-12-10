from datetime import datetime, timezone

from app.simulation.engine import SimulationConfig, SimulationEngine


def test_simulation_engine_lifecycle() -> None:
    engine = SimulationEngine(SimulationConfig(merchant_id="merchant_finsight_demo"))
    assert engine.status().status == "stopped"
    assert engine.start().status == "running"
    assert engine.pause().status == "paused"
    assert engine.resume().status == "running"
    assert engine.update_config(speed=5, interval_ms=500).speed == 5
    assert engine.status().interval_ms == 500


def test_generated_event_is_merchant_scoped() -> None:
    engine = SimulationEngine(SimulationConfig(merchant_id="merchant_finsight_demo"))
    event = engine.build_event("payment.captured", "pay_demo_0001")
    assert event.merchant_id == "merchant_finsight_demo"
    assert event.occurred_at.tzinfo is timezone.utc
    assert event.payload["simulation"] is True


def test_simulation_rejects_invalid_speed() -> None:
    try:
        SimulationConfig(merchant_id="merchant_finsight_demo", speed=3)
    except ValueError:
        assert True
    else:
        assert False
