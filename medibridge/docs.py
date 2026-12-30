"""Code-only helpers that work without a language model: lab results with the ranges printed on the report,
medicine lists with dosing abbreviations spelled out, a dictionary of common terms (English and Roman Urdu), warning
signs that need urgent help, a symptom diary summary, medicine reminders as a calendar file, scanned PDFs through
OCR, and a one-page card to take to the appointment. None of it diagnoses: it repeats what the document says.
"""

from __future__ import annotations

import csv
import re
import shutil
import subprocess
import tempfile
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

# --------------------------------------------------------------------------- lab results

LAB = re.compile(
    r"(?P<name>[A-Za-z][A-Za-z0-9 ()/%+-]{1,40}?)\s*[:=]?\s*(?P<value>\d+(?:\.\d+)?)\s*"
    r"(?P<unit>%|[a-zA-Zµμ/0-9^*.]+(?:/[a-zA-Z0-9.^]+)?)?\s*"
    r"[\(\[]\s*(?:ref(?:erence)?(?: range)?[:\s]*)?(?P<lo>\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(?P<hi>\d+(?:\.\d+)?)\s*"
    r"(?:[a-zA-Zµμ/%0-9.^]*)\s*[\)\]]"
)


def lab_results(text: str) -> List[Dict]:
    """Results written like 'HbA1c 64 mmol/mol (20 - 41)'. 'outside the printed range' compares the value with the
    range on the same line of the report; what that means is for the clinician to explain."""
    out = []
    for m in LAB.finditer(text):
        v, lo, hi = float(m["value"]), float(m["lo"]), float(m["hi"])
        if lo > hi:
            continue
        where = (
            "below the printed range" if v < lo else "above the printed range" if v > hi else "within the printed range"
        )
        out.append(
            {
                "test": m["name"].strip(" :"),
                "value": v,
                "unit": (m["unit"] or "").strip(),
                "range": f"{lo:g}-{hi:g}",
                "position": where,
            }
        )
    return out


# --------------------------------------------------------------------------- medicines

FREQ = {
    "od": "once a day",
    "om": "every morning",
    "on": "every night",
    "nocte": "at night",
    "mane": "in the morning",
    "bd": "twice a day",
    "bid": "twice a day",
    "tds": "three times a day",
    "tid": "three times a day",
    "qds": "four times a day",
    "qid": "four times a day",
    "prn": "only when needed",
    "stat": "once, straight away",
    "weekly": "once a week",
    "daily": "once a day",
    "twice daily": "twice a day",
    "once daily": "once a day",
}
TIMES = {
    "once a day": ["08:00"],
    "every morning": ["08:00"],
    "in the morning": ["08:00"],
    "every night": ["21:00"],
    "at night": ["21:00"],
    "twice a day": ["08:00", "20:00"],
    "three times a day": ["08:00", "14:00", "20:00"],
    "four times a day": ["08:00", "12:00", "16:00", "20:00"],
}
MED = re.compile(
    r"(?P<name>[A-Z][a-zA-Z-]{2,}(?: [a-zA-Z-]+)?)\s+(?P<dose>\d+(?:\.\d+)?\s*(?:mg|mcg|micrograms?|g|ml|units?|iu))(?![/\w])"
    r"(?:\s+(?:tablets?|capsules?|tabs?|caps?))?\s*(?P<freq>(?:once|twice) daily|weekly|daily|\b(?:od|om|on|nocte|mane|"
    r"bd|bid|tds|tid|qds|qid|prn|stat)\b)?",
    re.I,
)


def medicines(text: str) -> List[Dict]:
    """Medicine lines such as 'Metformin 500 mg BD' with the frequency in plain words and suggested reminder times."""
    out, seen = [], {x["test"].lower() for x in lab_results(text)}
    for m in MED.finditer(text):
        name = m["name"].strip()
        if name.lower() in seen or name.lower() in ("hba1c", "patient", "dose"):
            continue
        seen.add(name.lower())
        f = (m["freq"] or "").lower()
        plain = FREQ.get(f, f or "as written on the prescription")
        out.append(
            {"medicine": name, "dose": m["dose"].replace(" ", " "), "how_often": plain, "times": TIMES.get(plain, [])}
        )
    return out


def reminders_ics(meds: List[Dict], start: date, days: int = 7) -> str:
    """A calendar file with a reminder at each suggested time (check the times with your pharmacist)."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//MediBridge//reminders//EN"]
    n = 0
    for m in meds:
        for t in m["times"]:
            hh, mm = t.split(":")
            for d in range(days):
                day = start + timedelta(days=d)
                stamp = f"{day:%Y%m%d}T{hh}{mm}00"
                n += 1
                lines += [
                    "BEGIN:VEVENT",
                    f"UID:medibridge-{n}-{stamp}",
                    f"DTSTAMP:{stamp}",
                    f"DTSTART:{stamp}",
                    f"SUMMARY:{m['medicine']} {m['dose']}",
                    "BEGIN:VALARM",
                    "TRIGGER:PT0M",
                    "ACTION:DISPLAY",
                    f"DESCRIPTION:{m['medicine']}",
                    "END:VALARM",
                    "END:VEVENT",
                ]
    return "\r\n".join(lines + ["END:VCALENDAR"]) + "\r\n"


# --------------------------------------------------------------------------- words and warning signs

TERMS = {
    "hypertension": ("high blood pressure", "blood pressure zyada hona"),
    "hypotension": ("low blood pressure", "blood pressure kam hona"),
    "hyperglycaemia": ("high blood sugar", "khoon mein sugar zyada"),
    "hypoglycaemia": ("low blood sugar", "khoon mein sugar kam"),
    "hba1c": ("average blood sugar over about 3 months", "pichhle 3 mahine ki ausat sugar"),
    "egfr": ("how well the kidneys filter blood", "gurde khoon kitna saaf kar rahe hain"),
    "creatinine": ("a waste product the kidneys clear", "ek fuzla jo gurde nikalte hain"),
    "haemoglobin": ("the part of red blood cells that carries oxygen", "khoon ka woh hissa jo oxygen le jata hai"),
    "anaemia": ("fewer red blood cells or less haemoglobin than usual", "khoon ki kami"),
    "benign": ("not cancer", "cancer nahi"),
    "malignant": ("cancer", "cancer"),
    "lesion": ("an area of tissue that looks different", "jism ka woh hissa jo alag nazar aaye"),
    "chronic": ("long-lasting", "lambe arse se"),
    "acute": ("sudden or recent", "achanak ya haal hi mein"),
    "bilateral": ("on both sides", "dono taraf"),
    "unilateral": ("on one side", "ek taraf"),
    "fracture": ("a broken bone", "haddi toot jana"),
    "oedema": ("swelling from fluid", "pani se sujan"),
    "inflammation": ("swelling and redness, the body reacting", "sujan aur surkhi"),
    "tachycardia": ("a fast heartbeat", "dil ki dhadkan tez"),
    "bradycardia": ("a slow heartbeat", "dil ki dhadkan aahista"),
    "arrhythmia": ("an irregular heartbeat", "dil ki dhadkan be-tarteeb"),
    "myocardial infarction": ("a heart attack", "dil ka daura"),
    "angina": ("chest pain from the heart", "dil ki wajah se seene mein dard"),
    "dyspnoea": ("shortness of breath", "saans phoolna"),
    "pyrexia": ("fever", "bukhar"),
    "renal": ("about the kidneys", "gurdon se mutaliq"),
    "hepatic": ("about the liver", "jigar se mutaliq"),
    "cardiac": ("about the heart", "dil se mutaliq"),
    "pulmonary": ("about the lungs", "phephron se mutaliq"),
    "gastrointestinal": ("about the stomach and gut", "maide aur aanton se mutaliq"),
    "prognosis": ("the likely course of an illness", "bimari aage kaise chal sakti hai"),
    "biopsy": ("a small sample of tissue taken to test", "jaanch ke liye chhota sa tukda nikalna"),
    "mri": ("a scan using magnets", "maqnatees wala scan"),
    "ct": ("a scan using X-rays from many angles", "kai zawiyon se X-ray scan"),
    "ultrasound": ("a scan using sound waves", "awaz ki lehron wala scan"),
    "discharge": ("leaving hospital", "hospital se chhutti"),
    "follow-up": ("a later check", "baad mein dobara jaanch"),
    "referral": ("being sent to another service or specialist", "kisi aur mahir ke paas bhejna"),
    "contraindicated": ("should not be used", "istemal nahi karna chahiye"),
    "idiopathic": ("cause not known", "wajah maloom nahi"),
    "asymptomatic": ("without symptoms", "koi alamat nahi"),
    "cholesterol": ("a fat in the blood", "khoon mein charbi"),
    "ldl": ("'bad' cholesterol", "nuqsan deh cholesterol"),
    "hdl": ("'good' cholesterol", "faide mand cholesterol"),
    "tsh": ("a thyroid hormone test", "thyroid ka test"),
    "ecg": ("a heart tracing", "dil ki lakeeron wala test"),
    "bmi": ("weight for height", "qad ke hisaab se wazan"),
    "osteoarthritis": ("wear in the joints", "jodon ka ghisna"),
    "physiotherapy": ("treatment with exercise and movement", "warzish aur harkat se ilaj"),
}

RED_FLAGS = [
    (r"chest pain|seene mein dard|crushing pain", "chest pain"),
    (r"short(ness)? of breath|can'?t breathe|saans (nahi|ruk)", "trouble breathing"),
    (r"face (droop|drooping)|slurred speech|arm weakness|stroke", "signs of a stroke"),
    (r"suicid|end my life|khudkushi|self-?harm", "thoughts of harming yourself"),
    (r"severe bleeding|coughing (up )?blood|vomiting blood|khoon ki ulti", "serious bleeding"),
    (r"unconscious|passed out|fit|seizure|daura", "collapse or a fit"),
    (r"anaphyla|swollen (tongue|throat)", "a severe allergic reaction"),
]
URGENT = {
    "en": "If this is happening now: in the UK call 999 (or 111 if you are unsure); in Pakistan call 1122 or go to the "
    "nearest emergency department. If you are having thoughts of harming yourself, you can call Samaritans on 116 123 "
    "(UK) at any time.",
    "ur-roman": "Agar ye abhi ho raha hai: UK mein 999 (ya shak ho to 111) par call karein; Pakistan mein 1122 par call "
    "karein ya qareebi emergency jayein. Agar khud ko nuqsan pohanchane ke khayal aa rahe hain to UK mein Samaritans "
    "ko 116 123 par kisi bhi waqt call kar sakte hain.",
}


def explain_terms(text: str, lang: str = "en") -> List[Dict]:
    low = text.lower()
    out = []
    for term, (en, ur) in TERMS.items():
        if re.search(rf"\b{re.escape(term)}\b", low):
            out.append({"term": term, "meaning": en if lang == "en" else ur})
    return out


def red_flags(text: str) -> List[str]:
    return sorted({name for rx, name in RED_FLAGS if re.search(rx, text, re.I)})


def urgent_note(text: str, lang: str = "en") -> Optional[str]:
    return URGENT.get(lang, URGENT["en"]) if red_flags(text) else None


# --------------------------------------------------------------------------- diary, OCR, card


def diary_summary(path: Path, days: int = 30, today: Optional[date] = None) -> List[Dict]:
    """A symptom diary (date, symptom, severity 0-10, note) summed up per symptom for the appointment."""
    today = today or date.today()
    by: Dict[str, List] = defaultdict(list)
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            d = datetime.strptime(r["date"][:10], "%Y-%m-%d").date()
            if (today - d).days <= days:
                by[r["symptom"].strip().lower()].append((d, float(r.get("severity") or 0)))
    out = []
    for s, rows in by.items():
        rows.sort()
        sev = [x for _, x in rows]
        half = len(sev) // 2 or 1
        trend = (
            "getting worse"
            if sum(sev[-half:]) / half > sum(sev[:half]) / half + 1
            else "getting better"
            if sum(sev[-half:]) / half < sum(sev[:half]) / half - 1
            else "about the same"
        )
        out.append(
            {
                "symptom": s,
                "days": len(rows),
                "first": rows[0][0].isoformat(),
                "last": rows[-1][0].isoformat(),
                "worst": max(sev),
                "average": round(sum(sev) / len(sev), 1),
                "trend": trend,
            }
        )
    return sorted(out, key=lambda x: -x["days"])


def ocr_pdf(path: Path) -> str:
    """Text from a scanned PDF with pdftoppm and tesseract (both must be installed)."""
    if not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        raise RuntimeError("scanned PDFs need pdftoppm (poppler) and tesseract installed")
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["pdftoppm", "-r", "300", "-png", str(path), f"{d}/p"], check=True, capture_output=True)
        pages = sorted(Path(d).glob("p*.png"))
        return "\n".join(
            subprocess.run(["tesseract", str(p), "-", "-l", "eng"], capture_output=True, text=True).stdout
            for p in pages
        )


def card(text: str, questions: List[str] = (), lang: str = "en") -> str:
    """One page to take to the appointment: results with their printed ranges, medicines, terms and questions."""
    labs, meds, terms = lab_results(text), medicines(text), explain_terms(text, lang)
    t = {
        "en": (
            "Appointment card",
            "Results on the report",
            "Medicines",
            "Words explained",
            "My questions",
            "This card repeats the document; your clinician explains what it means for you.",
        ),
        "ur-roman": (
            "Appointment card",
            "Report ke nataij",
            "Dawaiyan",
            "Alfaaz ki wazahat",
            "Mere sawal",
            "Ye card sirf document dohrata hai; aap ke liye is ka matlab doctor batayenge.",
        ),
    }[lang]
    lines = [f"# {t[0]}", ""]
    if labs:
        lines += [f"## {t[1]}", "", "| Test | Value | Range on the report | |", "|---|---|---|---|"]
        lines += [f"| {x['test']} | {x['value']:g} {x['unit']} | {x['range']} | {x['position']} |" for x in labs] + [""]
    if meds:
        lines += [f"## {t[2]}", ""] + [f"- {m['medicine']} {m['dose']}: {m['how_often']}" for m in meds] + [""]
    if terms:
        lines += [f"## {t[3]}", ""] + [f"- **{x['term']}**: {x['meaning']}" for x in terms] + [""]
    lines += [f"## {t[4]}", ""] + ([f"- [ ] {q}" for q in questions] or ["- [ ] ", "- [ ] ", "- [ ] "])
    note = urgent_note(text, lang)
    if note:
        lines += ["", f"**{note}**"]
    lines += ["", t[5]]
    return "\n".join(lines) + "\n"
