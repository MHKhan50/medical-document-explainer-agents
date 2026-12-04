# MediBridge: Medical Document Explainer Agents

A local-first, multi-agent medical-document explainer and appointment-preparation assistant.

## What it does
- Extracts text from PDF, TXT and DOCX.
- Uses sequential agents for plain-language overview, terminology explanation, clinician-question preparation and safety review.
- Runs through a local Ollama model; no cloud LLM API is configured.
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

## Status

Version 0.1.0, prototype. Tests pass without a running model; explanations need a local Ollama model. Not medical advice and not a medical device.
