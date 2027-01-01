# MediBridge: Medical Document Explainer Agents

[![CI](https://github.com/MHKhan50/medical-document-explainer-agents/actions/workflows/ci.yml/badge.svg)](https://github.com/MHKhan50/medical-document-explainer-agents/actions/workflows/ci.yml)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25134239.svg)](https://doi.org/10.5281/zenodo.25134239)

A local-first, multi-agent medical-document explainer and appointment-preparation assistant.

**Main finding (real data):** The summaries are shorter, but barely easier to read.

## Without a language model: card, reminders, diary

These options work on the document itself, with no model, and repeat what it says without diagnosing.

```bash
python -m medibridge letter.pdf --card card.md --reminders medicines.ics      # add --ocr for a scanned PDF
python -m medibridge letter.txt --card card.md --lang "Roman Urdu" --diary symptoms.csv
python -m medibridge letter.pdf --level simple --lang Urdu                  # model explanation in three levels
```

| Part | What it does |
|---|---|
| Results | values written with a range, such as "HbA1c 64 mmol/mol (20-41)", marked within, above or below the range printed on the report |
| Medicines | lines such as "Metformin 500 mg BD" with BD, TDS, PRN and the rest in plain words, and reminder times as a calendar file to check with the pharmacist |
| Words | about 60 common medical terms explained in English and Roman Urdu |
| Warning signs | chest pain, breathing trouble, stroke signs, serious bleeding, collapse, severe allergy or thoughts of self-harm bring a note on calling 999 or 111 (UK), 1122 (Pakistan), or Samaritans |
| Diary | a symptom diary summed up per symptom (days, worst, average, getting better or worse) for the appointment |
| Card | one page with results, medicines, words and space for questions, identifiers masked first |
| Levels | simple, standard or detailed explanations from the model |

## Easy start (no terminal needed)

1. Download this repository (green **Code** button → **Download ZIP**) and unzip it, or clone it.
2. On a Mac, double-click **`start.command`** (the first time, right-click → Open, because it was downloaded).
   On Windows or Linux, run the same steps by hand: `pip install -r requirements.txt` then `streamlit run app.py`.
3. The page opens in your browser.

It uses a free local model through [Ollama](https://ollama.com): install it once and run `ollama pull qwen2.5:7b`. Nothing leaves your computer.

## Real-data study: are plain-language summaries of medical evidence actually plain?

`readability_study/readability_study.py` uses the Cochrane abstract / plain-language-summary pairs of Devaraj et
al. (NAACL 2021; CC BY 4.0; read from the authors' repository, not redistributed here): 3,568 training,
411 validation and 480 test pairs, each a technical abstract passage and the matching part of the
review's plain-language summary. Readability measures are computed in plain Python (syllables are estimated, so
grades are approximate). Medians over the 480 test pairs:

| Measure | Abstract | Plain-language summary | Pairs where the summary is lower |
|---|---|---|---|
| Flesch-Kincaid grade | 15.7 | 14.1 | 73% |
| SMOG grade | 17.3 | 15.8 | 75% |
| Words per sentence | 22.1 | 20.4 | 63% |
| Words of 3+ syllables | 27% | 24% | 77% |
| Words outside the 3,000 most common | 8.6% | 6.5% | 76% |
| Length (words) | 299 | 197 | 90% |

![Readability](readability_study/results/readability.png)

Findings:

1. **The summaries are shorter, but barely easier to read.** They are shorter in 90% of pairs, yet the median reading
   grade falls only from 15.7 to 14.1 (Flesch-Kincaid), and in 27% of pairs the summary scores harder
   than its abstract.
2. **Almost none reach the level advised for patient material.** 99.8% of summaries sit above US grade 8 and
   86% above grade 12 (university entry level).
3. **Simple measures only partly tell the two apart.** A logistic regression on all five measures separates abstracts
   from summaries with AUROC 0.75 on the test pairs (0.69 with the reading grade alone). This fits
   Devaraj et al., who found that a language-model measure separates technical from lay summaries better than
   existing readability heuristics.
4. For a medical-document explainer, "rewritten for the public" is not evidence of plain language; the output's
   own reading level should be measured and reported.

Limits: approximate syllable counts; readability formulas ignore meaning and layout; English only. Kaggle CPU
notebook: `notebooks/cochrane_readability_cpu.ipynb`.

## What it does
- Extracts text from PDF, TXT and DOCX.
- **Masks identifiers before the model sees the text**: names, dates of birth, NHS numbers, Pakistani CNIC numbers,
  UK and Pakistani phone numbers, emails and postcodes (clinical values stay).
- Uses sequential agents for plain-language overview, terminology explanation, clinician-question preparation and
  safety review, in **English, Roman Urdu or Urdu**.
- **Checks its own output in code** (0.2.0), following this repository's readability study:
  - measures the overview's reading grade and simplifies it once if it is above grade 8;
  - lists any number in the explanation that is not in the document;
  - lists wording that diagnoses, changes treatment, or says "normal" when the document does not.
  The results appear as a "Quality checks" section in every summary.
- Runs through a local Ollama model; no cloud LLM API is configured.
- Web app (`streamlit run app.py`) or command line (`python -m medibridge report.pdf --lang "Roman Urdu" --out summary.md`).
- Exports a Markdown summary.

## Safety boundary
This is **not** a diagnostic or treatment system. It must not be used to decide medication changes, interpret symptoms as a diagnosis, or delay care. A licensed clinician must interpret medical results in context. For emergencies, contact local emergency services. De-identify files before uploading; local processing does not remove the privacy risks of your own device.

## Setup
1. Install Python 3.11+ and [Ollama](https://ollama.com/).
2. Pull a model: `ollama pull qwen2.5:7b`
3. Create an environment and install:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   cp .env.example .env
   ```
4. Start Ollama, then run `streamlit run app.py`.
5. Tests: `pytest -q`.

## Agent workflow
Document Intake → Plain-language Overview → Terms Explainer → Clinician Question Builder → Safety Reviewer.

## Reliability notes
The model can make mistakes. Outputs are drafts, not verified clinical interpretations. The app deliberately avoids fabricated citations and treatment recommendations. Add formal clinical governance, security review, audit logging, and clinician validation before any real-world deployment.

## Limitations

- **Real-data study:** Approximate syllable counts; readability formulas ignore meaning and layout; English only.
- **Prototype:** Explanations need a local Ollama model. Not medical advice and not a medical device.

## Development

```bash
make install   # dependencies
make test      # unit tests
make lint      # ruff lint and format check
make run       # open the app at http://localhost:8501
make docker    # build and run the container
```

Every push runs lint and tests on Python 3.10 and 3.12 (GitHub Actions).

### Command line

```bash
pip install -e .
medibridge --help
```

`medibridge` is installed as a command; the page (`app.py` or `start.command`) works as before.

## Taking it home: easy page, audio, family summary

```bash
python -m medibridge letter.pdf --lang "Roman Urdu" --page letter.html      # large-text page for a phone
python -m medibridge letter.pdf --family --page family.html                 # short summary for the family
python -m medibridge letter.pdf --speak letter                              # spoken audio (Mac voice or Piper)
python -m medibridge letter.pdf --card card.md --page card.html             # no model needed
```

- **Easy page:** one self-contained HTML file with large text, high contrast and big buttons. **Read aloud** uses
  the phone's own voice, and **Print** gives a paper copy. Urgent warning signs are shown in red at the top, and
  Urdu pages run right to left. It needs no internet.
- **Family summary (`--family`):** what happened, what to do at home, which warning signs need A&E or an urgent call,
  and the next appointment. It includes only what the letter says.

<img src="docs/images/easy_page_phone.png" alt="The easy page on a phone" width="300">


## Use it as an MCP server

MCP (Model Context Protocol) is the open standard agents and AI apps use to find and call each other's tools.
`medibridge-mcp` (or `python -m medibridge.mcp_server`) starts medibridge as an MCP server over stdio, with no extra packages:
its commands become tools that MUAVİN, other agents, or any MCP client can call. Commands that serve, send, publish
or delete are not offered, so a person still takes those steps. A client configuration looks like:

```json
{"mcpServers": {"medibridge": {"command": "medibridge-mcp"}}}
```

## Authors

**Muzammal Hussain**

Software engineer, data scientist and AI researcher based in Glasgow, United Kingdom (ORCID: [0009-0001-2570-5686](https://orcid.org/0009-0001-2570-5686)).

## Medicines checked against their labels

`python -m medibridge letter.pdf --labels medicines.md` finds the medicines in a letter and checks every pair
against the official DailyMed labels through the medical claim checker (`medevidence interactions`). It quotes the
label sentences and always ends with the pharmacist question, because "not mentioned" does not mean safe.

## Physio notes as a home-exercise sheet

`python -m medibridge note.txt --physio sheet.md --clinic "MeetPhysio"` turns a SOAP note (as MeetPhysio writes
them) into a sheet for the patient: what the physio found, each exercise with sets, repetitions, hold and how often,
other advice, and when to stop and call the clinic. Shorthand (HEP, ROM, SLR, BD, x5/7) is spelled out. Add
`--lang "Roman Urdu"`, `--page` or `--speak` as for letters. Try `examples/physio_note.txt`.
