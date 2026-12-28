"""Command line: python -m medibridge report.txt [--lang "Roman Urdu"] [--out summary.md]"""

import argparse
import sys
from pathlib import Path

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
    a = ap.parse_args(argv)
    if not chat_available(a.model):
        print("Ollama is not running. Start it and run: ollama pull " + a.model, file=sys.stderr)
        return 2
    result = analyze_documents(read(Path(a.file)), a.question, a.model, a.lang)
    md = "\n\n".join(f"# {k}\n{v}" for k, v in result.items())
    if a.out:
        Path(a.out).write_text(md, encoding="utf-8")
        print(f"Written to {a.out}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
