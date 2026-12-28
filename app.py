import streamlit as st

from medibridge.core import LANGUAGES, analyze_documents, chat_available

st.set_page_config(page_title="MediBridge AI", page_icon="🩺", layout="wide")
st.title("🩺 MediBridge AI")
st.caption("Privacy-first medical document understanding and appointment preparation — not diagnosis or treatment.")
with st.sidebar:
    st.header("Settings")
    model = st.text_input("Ollama model", "qwen2.5:7b")
    language = st.selectbox("Explanation language", list(LANGUAGES))
    mask = st.checkbox("Mask names, NHS/CNIC numbers, phones, emails and postcodes first", value=True)
    st.caption("Local mode uses Ollama on your computer. Your files are not sent to a cloud API by this app.")
    st.write("Ollama:", "Connected" if chat_available(model) else "Not detected")
    st.warning("Do not use this app for emergencies. Contact local emergency services.")
st.info("Upload a report or paste text. Remove names, addresses, dates of birth and other identifiers first.")
uploaded = st.file_uploader("Upload medical document (PDF, TXT, DOCX)", type=["pdf", "txt", "docx"])
pasted = st.text_area("Or paste report text", height=180, placeholder="Paste de-identified report text here…")
question = st.text_input(
    "What would you like help understanding?",
    "Explain the main findings in plain language and list questions I can ask my clinician.",
)
if st.button("Analyze safely", type="primary"):
    content = pasted.strip()
    if uploaded:
        try:
            if uploaded.name.lower().endswith(".txt"):
                content += "\n" + uploaded.getvalue().decode("utf-8", errors="replace")
            elif uploaded.name.lower().endswith(".pdf"):
                import io

                from pypdf import PdfReader

                reader = PdfReader(io.BytesIO(uploaded.getvalue()))
                content += "\n" + "\n".join(p.extract_text() or "" for p in reader.pages)
            else:
                import io

                from docx import Document

                doc = Document(io.BytesIO(uploaded.getvalue()))
                content += "\n" + "\n".join(p.text for p in doc.paragraphs)
        except Exception as e:
            st.error(f"Could not read file: {e}")
            st.stop()
    if not content.strip():
        st.error("Please upload a document or paste text.")
        st.stop()
    with st.spinner("Running the medical-document agents…"):
        result = analyze_documents(content, question, model, language, mask)
    for heading, body in result.items():
        with st.expander(heading, expanded=True):
            st.markdown(body)
    st.download_button(
        "Download summary (.md)", "\n\n".join(f"# {k}\n{v}" for k, v in result.items()), "medibridge_summary.md"
    )
st.divider()
st.caption(
    "MediBridge AI is an educational and administrative support tool. It does not diagnose, recommend treatment, interpret results as a clinician, or replace professional care."
)
