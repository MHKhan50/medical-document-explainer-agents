from pathlib import Path

from medibridge import physio

NOTE = (Path(__file__).resolve().parents[1] / "examples" / "physio_note.txt").read_text()


def test_exercises_read_from_soap_plan():
    ex = physio.exercises(NOTE)
    assert [e["exercise"] for e in ex] == ["Quad sets", "Straight leg raise", "Wall sit"]
    assert (ex[0]["sets"], ex[0]["reps"], ex[0]["hold_seconds"], ex[0]["how_often"]) == (3, 10, 5, "twice a day")
    assert ex[1]["how_often"] == "5 days a week" and ex[2]["hold_seconds"] == 20


def test_sheet_keeps_assessment_other_advice_and_warning():
    s = physio.sheet(NOTE, clinic="MeetPhysio")
    assert "Patellofemoral pain left knee" in s and "Ice 15 min" in s and "follow-up 2 weeks" in s
    assert "contact the clinic" in s and "MeetPhysio" in s
    assert "rok dein" in physio.sheet(NOTE, "ur-roman")
