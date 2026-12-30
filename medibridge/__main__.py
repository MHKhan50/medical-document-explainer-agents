"""Command line: python -m medibridge report.txt [--lang "Roman Urdu"] [--out summary.md]"""

import argparse
import sys
from pathlib import Path

from . import docs
from .core import LANGUAGES, analyze_documents, chat_available


def read(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages)
    if path.suffix.lower() == ".docx":
        from docx import Document

        return "\n".join(p.text for p in Document(str(path)).paragraphs)
    return path.read_text(encoding="utf-8", errors="replace")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="medibridge", description="Explain a medical document in plain language")
    ap.add_argument("file")
    ap.add_argument(
        "--question", default="Explain the main findings in plain language and list questions for my clinician."
    )
    ap.add_argument("--lang", default="English", choices=list(LANGUAGES))
    ap.add_argument("--model", default="qwen2.5:7b")
    ap.add_argument("--out", help="write the summary as Markdown here")
    ap.add_argument("--level", default="standard", choices=["simple", "standard", "detailed"])
    ap.add_argument("--card", help="write a one-page appointment card here (no model needed)")
    ap.add_argument("--reminders", help="write medicine reminders as a calendar file (.ics) here (no model needed)")
    ap.add_argument("--diary", help="symptom diary CSV (date, symptom, severity) to summarise for the appointment")
    ap.add_argument("--ocr", action="store_true", help="read a scanned PDF with tesseract")
    a = ap.parse_args(argv)
    if a.card or a.reminders or a.diary:
        return code_only(a)
    if not chat_available(a.model):
        print("Ollama is not running. Start it and run: ollama pull " + a.model, file=sys.stderr)
        return 2
    text = docs.ocr_pdf(Path(a.file)) if a.ocr else read(Path(a.file))
    result = analyze_documents(text, a.question, a.model, a.lang, level=a.level)
    md = "\n\n".join(f"# {k}\n{v}" for k, v in result.items())
    if a.out:
        Path(a.out).write_text(md, encoding="utf-8")
        print(f"Written to {a.out}")
    else:
        print(md)
    return 0


def code_only(a) -> int:
    from datetime import date

    from .checks import deidentify

    text = docs.ocr_pdf(Path(a.file)) if a.ocr else read(Path(a.file))
    text, _ = deidentify(text)
    lang = "ur-roman" if a.lang == "Roman Urdu" else "en"
    if a.card:
        Path(a.card).write_text(docs.card(text, lang=lang), encoding="utf-8")
        print(f"Card written to {a.card}")
    if a.reminders:
        meds = docs.medicines(text)
        Path(a.reminders).write_text(docs.reminders_ics(meds, date.today()), encoding="utf-8")
        print(f"{len(meds)} medicine(s); reminders written to {a.reminders} (check the times with your pharmacist)")
    if a.diary:
        for row in docs.diary_summary(Path(a.diary)):
            print(f"{row['symptom']}: {row['days']} day(s), worst {row['worst']:g}/10, {row['trend']}")
    note = docs.urgent_note(text, lang)
    if note:
        print(note)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
