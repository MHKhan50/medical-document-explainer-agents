import medibridge.core as core
from medibridge.checks import deidentify, reading_grade, unsafe_phrases, unsupported_numbers

REPORT = """Patient name: Ali Khan
DOB: 01/02/1980
NHS No: 943 476 5919
Phone 07700 900123, email ali@example.com, postcode G12 8QQ
Haemoglobin 128 g/L. HbA1c 52 mmol/mol, which is above the target of 48 stated by the lab."""


def test_deidentify_masks_uk_and_pakistan_identifiers():
    text, counts = deidentify(REPORT + "\nCNIC 35202-1234567-1, +92 300 1234567")
    for gone in (
        "Ali Khan",
        "01/02/1980",
        "943 476 5919",
        "07700 900123",
        "ali@example.com",
        "G12 8QQ",
        "35202-1234567-1",
    ):
        assert gone not in text
    assert "128 g/L" in text and "52 mmol/mol" in text  # clinical values stay
    assert counts["email"] == 1 and counts["cnic"] == 1


def test_reading_grade_orders_simple_below_technical():
    simple = "Your blood sugar test is a bit high. Ask your doctor what this means for you."
    hard = "Glycated haemoglobin concentrations demonstrate suboptimal glycaemic regulation necessitating evaluation."
    assert reading_grade(simple) < 8 < reading_grade(hard)


def test_unsupported_numbers_and_unsafe_wording():
    out = "Your HbA1c is 52, above 48. Some people take 500 mg metformin. You have diabetes. Stop taking your tablets."
    assert unsupported_numbers(out, REPORT) == ["500"]
    risky = unsafe_phrases(out, REPORT)
    assert "You have" in risky and "Stop taking" in risky
    assert unsafe_phrases("Your kidney test is normal.", "eGFR 90, normal range") == []
    assert unsafe_phrases("Your kidney test is normal.", "eGFR 90") == ["is normal"]


def test_analysis_masks_identifiers_simplifies_and_reports(monkeypatch):
    seen = []

    def fake_ask(model, prompt, text):
        seen.append(text)
        if prompt.startswith("Rewrite this text"):
            return "Your blood sugar is a bit high. Ask your doctor about it."
        return "Glycated haemoglobin concentrations demonstrate suboptimal glycaemic regulation, value 52 and 999."

    monkeypatch.setattr(core, "ask", fake_ask)
    out = core.analyze_documents(REPORT, "What does this mean?", language="English")
    assert all("Ali Khan" not in t and "943 476 5919" not in t for t in seen)
    checks = out["Quality checks"]
    assert "simplified once" in checks and "999" in checks and "nhs_number" in checks
    assert out["Plain-language overview"].startswith("Your blood sugar")


def test_roman_urdu_instruction_reaches_the_model(monkeypatch):
    prompts = []
    monkeypatch.setattr(core, "ask", lambda m, p, t: prompts.append(p) or "Aap ka HbA1c 52 hai.")
    out = core.analyze_documents(REPORT, "?", language="Roman Urdu")
    assert all("Roman Urdu" in p for p in prompts) and "Reading grade" not in out["Quality checks"]
