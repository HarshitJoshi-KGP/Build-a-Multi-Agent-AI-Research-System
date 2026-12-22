"""Runs the real Streamlit script with the LLM stages faked."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import pipeline

APP = str(Path(__file__).parent.parent / "app.py")


def start():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.text_input[0].set_value("solid-state batteries")
    return app.button[0].click().run()


@pytest.fixture
def stages(monkeypatch):
    monkeypatch.setattr(pipeline, "run_search", lambda topic: "found")
    monkeypatch.setattr(pipeline, "run_reader", lambda topic, search: "read")
    monkeypatch.setattr(pipeline, "run_writer", lambda topic, research: "# Draft one")
    monkeypatch.setattr(
        pipeline, "run_reviser",
        lambda *a: "# Draft two\n- R&D <5% **bold**\nhttps://x.example/?a=1&b=2",
    )
    monkeypatch.setattr(pipeline, "review", lambda report: {
        "report": report, "feedback": "ok", "score": 5 if "one" in report else 9,
    })


def test_app_revises_and_shows_the_best_draft(stages):
    app = start()
    assert not app.exception and not app.error
    assert app.session_state.stage == "complete"
    assert app.session_state.results["writer"].startswith("# Draft two")
    assert any("5/10 → 9/10" in c.value for c in app.caption)


def test_failure_shows_an_error_and_no_invented_report(stages, monkeypatch):
    def broken(topic):
        raise ImportError("No module named 'tavily'")
    monkeypatch.setattr(pipeline, "run_search", broken)
    app = start()
    assert "tavily" in app.error[0].value
    assert app.session_state.stage == "idle"
    assert "writer" not in app.session_state.results
