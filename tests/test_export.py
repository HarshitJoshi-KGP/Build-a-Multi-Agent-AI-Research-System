"""Exports must survive whatever text an LLM writes."""
import re
from datetime import datetime
from html import escape
from pathlib import Path

import pytest

SOURCE = (Path(__file__).parent.parent / "app.py").read_text(encoding="utf-8")
SCOPE = {"io": __import__("io"), "re": re, "datetime": datetime, "escape": escape}
exec(SOURCE[SOURCE.index("def generate_pdf"):SOURCE.index("# ── Session State")], SCOPE)


@pytest.mark.parametrize("text", [
    "# Title with **bold** & more",
    "- p < 0.05 and x<y",
    "Use the <div> tag, or </b> on its own",
    "**a *b** c*",
    "2 * 3 * 4 = 24",
    "- [Source](https://x.example/?a=1&b=2)",
])
@pytest.mark.parametrize("make", ["generate_pdf", "generate_docx"])
def test_export_accepts_any_text(make, text):
    assert len(SCOPE[make]("Topic <b & co", text, "Score: 5/10\n" + text)) > 1000
