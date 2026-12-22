from types import SimpleNamespace

import pytest

import pipeline


class Fake:
    """Stands in for an agent or chain: replays outputs and records inputs."""

    def __init__(self, *outputs):
        self.outputs, self.calls = list(outputs), []

    def invoke(self, payload):
        self.calls.append(payload)
        return self.outputs.pop(0)


def message(content):
    return {"messages": [SimpleNamespace(content=content)]}


@pytest.fixture
def wire(monkeypatch):
    def _wire(critiques, revisions=()):
        fakes = {
            "search_agent": Fake(message("S" * 3000 + " https://end.example")),
            "reader_agent": Fake(message("scraped")),
            "writer_chain": Fake("draft 1"),
            "critic_chain": Fake(*critiques),
            "reviser_chain": Fake(*revisions),
        }
        for name, fake in fakes.items():
            monkeypatch.setattr(pipeline, f"build_{name}", lambda fake=fake: fake)
        return fakes
    return _wire


@pytest.mark.parametrize("text, expected", [
    ("Score: 7/10", 7), ("**Score:** 8.5/10", 8.5), ("score: 10 / 10", 10),
    ("Score: 70/10", None), ("Score: 7/100", None), ("Great report", None),
])
def test_parse_score(text, expected):
    assert pipeline.parse_score(text) == expected


def test_good_report_is_not_revised(wire):
    fakes = wire(["Score: 8/10"])
    result = pipeline.run_research_pipeline("t")
    assert result["report"] == "draft 1"
    assert fakes["reviser_chain"].calls == []


def test_low_score_is_revised_with_the_feedback(wire):
    fakes = wire(["Score: 5/10 add dates", "Score: 9/10"], ["draft 2"])
    result = pipeline.run_research_pipeline("t")
    assert result["report"] == "draft 2" and result["scores"] == [5, 9]
    call = fakes["reviser_chain"].calls[0]
    assert "add dates" in call["feedback"] and call["report"] == "draft 1"
    assert "scraped" in call["research"]


def test_revisions_are_capped(wire):
    fakes = wire(["Score: 3/10"] * 3, ["draft 2", "draft 3"])
    pipeline.run_research_pipeline("t")
    assert len(fakes["reviser_chain"].calls) == pipeline.MAX_REVISIONS


def test_worse_revisions_are_discarded(wire):
    wire(["Score: 7/10", "Score: 4/10", "Score: 6/10"], ["draft 2", "draft 3"])
    result = pipeline.run_research_pipeline("t")
    assert result["report"] == "draft 1" and result["feedback"] == "Score: 7/10"


def test_unreadable_score_stops_the_loop(wire):
    fakes = wire(["no score here"])
    assert pipeline.run_research_pipeline("t")["score"] is None
    assert fakes["reviser_chain"].calls == []


def test_reader_gets_all_search_results_and_is_told_to_scrape(wire):
    fakes = wire(["Score: 9/10"])
    pipeline.run_research_pipeline("t")
    prompt = fakes["reader_agent"].calls[0]["messages"][0][1]
    assert "https://end.example" in prompt and "scrape" in prompt


def test_block_style_message_content():
    assert pipeline._final_text(message([{"type": "text", "text": "a"}, "b"])) == "ab"
