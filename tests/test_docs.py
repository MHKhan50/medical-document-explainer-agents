from datetime import date

from medibridge import docs as D
from medibridge.__main__ import main

TEXT = """Discharge summary. HbA1c: 64 mmol/mol (20 - 41). eGFR 58 mL/min (90-120). Haemoglobin 13.1 g/dL (12.0-15.5)
Medicines: Metformin 500 mg BD, Ramipril 5 mg OD, Paracetamol 1 g PRN. Hypertension noted. Follow-up in 6 weeks."""


def test_labs_medicines_terms():
    labs = {x["test"]: x for x in D.lab_results(TEXT)}
    assert (
        labs["HbA1c"]["position"] == "above the printed range" and labs["eGFR"]["position"] == "below the printed range"
    )
    assert labs["Haemoglobin"]["position"] == "within the printed range"
    meds = {m["medicine"]: m for m in D.medicines(TEXT)}
    assert set(meds) == {"Metformin", "Ramipril", "Paracetamol"}
    assert meds["Metformin"]["how_often"] == "twice a day" and meds["Paracetamol"]["times"] == []
    terms = {t["term"]: t["meaning"] for t in D.explain_terms(TEXT, "ur-roman")}
    assert terms["hypertension"] == "blood pressure zyada hona"


def test_red_flags_reminders_diary_card(tmp_path):
    assert D.red_flags("I have chest pain and shortness of breath") == ["chest pain", "trouble breathing"]
    assert "1122" in D.urgent_note("seene mein dard", "ur-roman") and D.urgent_note(TEXT) is None
    ics = D.reminders_ics(D.medicines(TEXT), date(2027, 1, 1), days=2)
    assert ics.count("BEGIN:VEVENT") == 6 and "DTSTART:20270101T080000" in ics
    diary = tmp_path / "d.csv"
    diary.write_text(
        "date,symptom,severity\n2027-01-01,headache,2\n2027-01-02,headache,3\n2027-01-08,headache,7\n"
        "2027-01-09,headache,8\n"
    )
    s = D.diary_summary(diary, today=date(2027, 1, 10))[0]
    assert s["days"] == 4 and s["worst"] == 8 and s["trend"] == "getting worse"
    c = D.card(TEXT, ["Why is my eGFR low?"])
    assert "| HbA1c | 64 mmol/mol | 20-41 | above the printed range |" in c and "- [ ] Why is my eGFR low?" in c


def test_cli_without_model(tmp_path):
    f = tmp_path / "letter.txt"
    f.write_text(TEXT)
    assert main([str(f), "--card", str(tmp_path / "card.md"), "--reminders", str(tmp_path / "r.ics")]) == 0
    assert (tmp_path / "card.md").exists() and "VCALENDAR" in (tmp_path / "r.ics").read_text()
