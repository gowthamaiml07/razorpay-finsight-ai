from threading import Event
from types import SimpleNamespace

import pytest

from app.ai import gemini


@pytest.mark.parametrize(("status", "category"), [(403, "auth_failed"), (429, "rate_limited"), (503, "provider_unavailable")])
def test_sdk_status_and_provider_message_redaction(status, category):
    error = RuntimeError("provider echoed confidential request text")
    error.code = status

    assert gemini.classify_provider_error(error) == category
    assert "confidential request text" not in gemini.sanitize_provider_error(error)


@pytest.mark.parametrize("streaming", [False, True])
def test_model_discovery_respects_interactive_deadline(monkeypatch, streaming):
    release = Event()
    completed = Event()

    def slow_selection(_model):
        try:
            assert release.wait(2)
        finally:
            completed.set()

    monkeypatch.setattr(gemini, "_client_or_raise", lambda: SimpleNamespace())
    monkeypatch.setattr(gemini, "select_model", slow_selection)
    try:
        with pytest.raises(gemini.GeminiError, match="model selection") as error:
            if streaming:
                next(gemini.stream_text(model="test", input_text="probe", timeout=0.05))
            else:
                gemini.generate_json(model="test", input_text="probe", schema={}, timeout=0.05)
        assert error.value.category == "timeout"
    finally:
        release.set()
        completed.wait(2)
