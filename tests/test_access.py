from pathlib import Path

import pytest

from medibridge import access
from medibridge.__main__ import main

EX = Path(__file__).resolve().parents[1] / "examples" / "discharge_letter.txt"


def test_easy_page_is_self_contained_and_readable():
    md = "# What happened\nYou had a chest infection.\n\n# What to do\n- Take amoxicillin\n- Rest"
    page = access.easy_page(md, urgent="Go to A&E if you cannot breathe.")
    assert "<h2>What happened</h2>" in page and "<li>Take amoxicillin</li>" in page
    assert "speechSynthesis" in page and "http" not in page.split("<body>")[1]
    assert 'class="urgent"' in page


def test_urdu_page_right_to_left():
    assert 'dir="rtl"' in access.easy_page("# خلاصہ\nآرام کریں", lang="Urdu")


def test_text_is_escaped():
    assert "<script>alert" not in access.easy_page("# x\n<script>alert(1)</script>")


def test_speak_uses_mac_voice(tmp_path, monkeypatch):
    calls = []
    monkeypatch.delenv("PIPER_VOICE", raising=False)
    monkeypatch.setattr(access.shutil, "which", lambda n: "/usr/bin/say" if n == "say" else None)
    out = access.speak_to_file("# Hello\nRest", tmp_path / "a", runner=lambda cmd, **k: calls.append(cmd))
    assert out.suffix == ".aiff" and calls[0][0] == "say" and "#" not in calls[0][-1]


def test_no_voice(tmp_path, monkeypatch):
    monkeypatch.setattr(access.shutil, "which", lambda n: None)
    with pytest.raises(RuntimeError):
        access.speak_to_file("x", tmp_path / "a", runner=lambda *a, **k: None)


def test_card_page_without_model(tmp_path):
    page = tmp_path / "card.html"
    assert main([str(EX), "--card", str(tmp_path / "card.md"), "--page", str(page)]) == 0
    assert "Read aloud" in page.read_text(encoding="utf-8")
