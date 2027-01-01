"""Physiotherapy notes (SOAP, as MeetPhysio writes them) turned into a home-exercise sheet for the patient.

No model is needed. The note's Plan and exercise lines are read for the exercise name, sets, repetitions, holds and
how often; the Assessment is kept as the physio wrote it. Clinical shorthand is spelled out (ROM, HEP, reps, x3/7).
The sheet tells the patient to stop and contact the clinic if pain gets worse, and keeps the physio's own words for
anything it cannot read.
"""

from __future__ import annotations

import re
from typing import Dict, List

SHORT = {r"\bHEP\b": "home exercise programme", r"\bROM\b": "range of movement", r"\breps?\b": "repetitions",
         r"\bbilat(?:eral)?\b": "both sides", r"\bL\b": "left", r"\bR\b": "right", r"\bSLR\b": "straight leg raise",
         r"\bBD\b": "twice a day", r"\bTDS\b": "three times a day", r"\bOD\b": "once a day",
         r"\bx\s?(\d)/7\b": r"\1 days a week", r"\bx\s?(\d)/52\b": r"for \1 weeks", r"\bf/u\b": "follow-up",
         r"\bpt\b": "patient", r"\bNRS\b": "pain score"}
SECTION = re.compile(r"^\s*(S|O|A|P|Subjective|Objective|Assessment|Plan)\s*[:\-]\s*(.*)$", re.I)
EX = re.compile(r"(?P<name>[A-Za-z][A-Za-z /'-]{2,40}?)\s*[:\-]?\s*(?P<sets>\d+)\s*(?:x|sets? of)\s*(?P<reps>\d+)"
                r"(?:\s*(?:reps?|repetitions))?(?:.*?hold\s*(?P<hold>\d+)\s*s(?:ec(?:ond)?s?)?)?(?P<rest>.*)$", re.I)
WARN = {"en": "Stop the exercise and contact the clinic if your pain gets clearly worse, or if you notice new "
              "numbness, weakness or swelling.",
        "ur-roman": "Agar dard wazeh taur par barh jaye, ya nayi sun-pan, kamzori ya sojan ho, to exercise rok dein aur "
                    "clinic se rabta karein."}


def plain(text: str) -> str:
    for k, v in SHORT.items():
        text = re.sub(k, v, text)
    return text


def sections(note: str) -> Dict[str, str]:
    out: Dict[str, List[str]] = {}
    cur = "Notes"
    names = {"s": "Subjective", "o": "Objective", "a": "Assessment", "p": "Plan"}
    for line in note.splitlines():
        m = SECTION.match(line)
        if m:
            cur = names.get(m.group(1).lower(), m.group(1).title())
            line = m.group(2)
        if line.strip():
            out.setdefault(cur, []).append(line.strip())
    return {k: "\n".join(v) for k, v in out.items()}


def exercises(note: str) -> List[Dict]:
    out = []
    for line in note.splitlines():
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)]|P\s*:)\s*", "", line)
        m = EX.search(line)
        if not m:
            continue
        rest = plain(m["rest"] or "").strip(" ,.;")
        out.append({"exercise": plain(m["name"].strip()).capitalize(), "sets": int(m["sets"]), "reps": int(m["reps"]),
                    "hold_seconds": int(m["hold"]) if m["hold"] else None, "how_often": rest, "as_written": line.strip()})
    return out


def sheet(note: str, lang: str = "en", clinic: str = "the clinic") -> str:
    sec, ex = sections(note), exercises(note)
    ur = lang == "ur-roman"
    lines = ["# " + ("Ghar ki exercises" if ur else "Your home exercises"), ""]
    if sec.get("Assessment"):
        lines += ["## " + ("Physio ne kya dekha" if ur else "What your physio found"), "", plain(sec["Assessment"]), ""]
    lines += ["## " + ("Exercises" if ur else "Exercises"), ""]
    if ex:
        lines += ["| Exercise | Sets | Repetitions | Hold | How often |", "|---|---|---|---|---|"]
        for e in ex:
            hold = f"{e['hold_seconds']} s" if e["hold_seconds"] else ""
            lines.append(f"| {e['exercise']} | {e['sets']} | {e['reps']} | {hold} | {e['how_often']} |")
    else:
        lines.append(plain(sec.get("Plan", "Ask your physio for your exercise list.")))
    other = [x for x in sec.get("Plan", "").splitlines() if not EX.search(x) and not re.fullmatch(r"\s*HEP:?\s*", x)]
    if other:
        lines += ["", "## " + ("Baqi mashware" if ur else "Other advice"), ""] + [f"- {plain(x)}" for x in other]
    lines += ["", f"**{WARN['ur-roman' if ur else 'en']}**", "",
              f"Written from your physio's notes at {clinic}. If anything here differs from what you were shown, "
              "follow your physio."]
    return "\n".join(lines) + "\n"
