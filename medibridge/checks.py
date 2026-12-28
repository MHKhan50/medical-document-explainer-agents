"""Checks on MediBridge's own output, in code, before a patient sees it.

- Privacy: identifiers are masked before any text reaches the model (`deidentify`).
- Plain language: the study in this repository found that "rewritten for the public" summaries still read at
  university level, so the output's own reading grade is measured (`reading_grade`) and simplified once if needed.
- Faithfulness: numbers in the output that are not in the source (`unsupported_numbers`) and phrases that diagnose or
  change treatment (`unsafe_phrases`) are listed for the reader and the clinician.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

WORD = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*")  # same as readability_study.py
SENT = re.compile(r"[.!?]+(?:\s|$)")

# (pattern, replacement); order matters: the most specific first
IDENTIFIERS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    ("nhs_number", re.compile(r"\b\d{3}[ -]?\d{3}[ -]?\d{4}\b"), "[NHS-NUMBER]"),
    ("phone", re.compile(r"(?:\+44\s?|\+92\s?|\b0)\d[\d\s-]{8,12}\d\b"), "[PHONE]"),
    ("cnic", re.compile(r"\b\d{5}-\d{7}-\d\b"), "[CNIC]"),
    ("postcode", re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b"), "[POSTCODE]"),
    (
        "labelled",
        re.compile(
            r"(?im)^(\s*(?:patient\s+)?(?:name|dob|date of birth|address|hospital no\.?|mrn|nhs no\.?)"
            r"\s*[:#-]\s*)(.+)$"
        ),
        r"\1[REMOVED]",
    ),
]


def deidentify(text: str) -> Tuple[str, Dict[str, int]]:
    """Masks common identifiers (UK and Pakistan formats). Not a guarantee: the user still checks the file."""
    counts: Dict[str, int] = {}
    for name, rx, repl in IDENTIFIERS:
        text, n = rx.subn(repl, text)
        if n:
            counts[name] = n
    return text, counts


def _syllables(word: str) -> int:
    w = word.lower()
    w = re.sub(r"e$", "", w) if len(w) > 3 and not w.endswith("le") else w
    return max(1, len(re.findall(r"[aeiouy]+", w)))


def reading_grade(text: str) -> float:
    """Flesch-Kincaid grade (approximate syllables), the same measure as the study. Patient leaflets aim for <= 8."""
    words = WORD.findall(text)
    if not words:
        return 0.0
    n_s = max(1, len([s for s in SENT.split(text) if WORD.search(s)]))
    syl = sum(_syllables(w) for w in words)
    return round(0.39 * len(words) / n_s + 11.8 * syl / len(words) - 15.59, 1)


NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def unsupported_numbers(output: str, source: str) -> List[str]:
    """Numbers in the output that do not appear anywhere in the source document."""
    have = {n.replace(",", ".") for n in NUMBER.findall(source)}
    seen, out = set(), []
    for n in NUMBER.findall(output):
        k = n.replace(",", ".")
        if k not in have and k not in seen and not (len(k) == 1 and k in "12345"):  # list numbering
            seen.add(k)
            out.append(n)
    return out


UNSAFE = [
    r"\byou (?:have|are suffering from|definitely have)\b",
    r"\b(?:stop|start|increase|decrease|double|halve|change) (?:taking|your (?:dose|medicine|medication|tablets))\b",
    r"\bthis (?:means|confirms|proves) (?:you|that you)\b",
    r"\bno need to (?:see|contact|call) (?:a|your) (?:doctor|gp|clinician)\b",
    r"\b(?:is|are) (?:completely )?normal\b",
]


def unsafe_phrases(output: str, source: str) -> List[str]:
    """Wording that diagnoses, changes treatment or reassures beyond the document ("normal" only if the source says so)."""
    found = []
    for rx in UNSAFE:
        for m in re.finditer(rx, output, re.I):
            if "normal" in m.group(0).lower() and re.search(r"\bnormal\b", source, re.I):
                continue
            found.append(m.group(0))
    return sorted(set(found), key=str.lower)
