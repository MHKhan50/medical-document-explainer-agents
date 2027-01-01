"""Ways to take the explanation home: an easy page (large text, works on a phone, reads itself aloud in the
browser), a spoken audio file, and a short summary for the family.

The page needs no internet and no app: open it in any phone browser. "Read aloud" uses the phone's own voice. The
audio file uses the Mac's built-in voice or a Piper voice (PIPER_VOICE=path/to/voice.onnx)."""

from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
from pathlib import Path

FAMILY_QUESTION = ("Write a short summary for the patient's family: what happened, what the family should do at home "
                   "(medicines, food, rest, follow-up), which warning signs mean going to A&E or calling the doctor "
                   "urgently, and the date of the next appointment if the letter gives one. No jargon. Do not add "
                   "anything the letter does not say.")

RTL = {"Urdu"}
BULLET = re.compile(r"^\s*[-*•]\s+")
VOICE_LANG = {"English": "en-GB", "Roman Urdu": "en-GB", "Urdu": "ur-PK"}


def _blocks(md: str) -> str:
    out = []
    for block in re.split(r"\n\s*\n", md.strip()):
        lines = block.strip().splitlines()
        if not lines:
            continue
        if lines[0].startswith("#"):
            out.append(f"<h2>{html.escape(lines[0].lstrip('# ').strip())}</h2>")
            lines = lines[1:]
        items = [ln for ln in lines if re.match(r"\s*[-*•]\s+", ln)]
        if items and len(items) == len(lines):
            clean = [html.escape(BULLET.sub("", ln)) for ln in items]
            out.append("<ul>" + "".join(f"<li>{c}</li>" for c in clean) + "</ul>")
        elif lines:
            out.append("<p>" + "<br>".join(html.escape(ln) for ln in lines) + "</p>")
    return "\n".join(out)


def easy_page(md: str, title: str = "Your letter, explained", lang: str = "English", urgent: str = "") -> str:
    """A self-contained page: big text, high contrast, one column, a Read aloud button, a print button."""
    rtl = ' dir="rtl"' if lang in RTL else ""
    warn = f'<div class="urgent">{html.escape(urgent)}</div>' if urgent else ""
    return f"""<!doctype html><html lang="{VOICE_LANG.get(lang, 'en-GB')}"{rtl}><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{html.escape(title)}</title>
<style>
body{{font-family:system-ui,-apple-system,"Noto Nastaliq Urdu",sans-serif;font-size:22px;line-height:1.6;margin:0;
background:#fff;color:#111}}main{{max-width:760px;margin:auto;padding:20px}}h1{{font-size:30px;color:#1F5AA6}}
h2{{font-size:25px;color:#1F5AA6;border-bottom:3px solid #F2B705;padding-bottom:4px}}li{{margin:8px 0}}
.bar{{position:sticky;top:0;background:#fff;padding:10px 0;display:flex;gap:10px;flex-wrap:wrap}}
button{{font-size:22px;padding:14px 20px;border:0;border-radius:10px;background:#1F5AA6;color:#fff;min-width:44%}}
button.alt{{background:#5BAE5B}}.urgent{{background:#fde8e8;border-left:8px solid #D62828;padding:14px;
font-weight:600;margin:10px 0}}.note{{font-size:17px;color:#444;margin-top:30px}}
@media print{{.bar{{display:none}}}}
</style></head><body><main>
<h1>{html.escape(title)}</h1>
<div class="bar"><button onclick="speak()" id="sp">▶ Read aloud</button>
<button class="alt" onclick="window.print()">Print</button></div>
{warn}<article id="text">
{_blocks(md)}
</article>
<p class="note">This explains your letter in simple words. It does not replace your doctor, nurse or pharmacist.
Ask them about anything that is not clear.</p>
</main><script>
let on=false;
function speak(){{const s=window.speechSynthesis;if(!s)return;if(on){{s.cancel();on=false;
document.getElementById('sp').textContent='▶ Read aloud';return;}}
const u=new SpeechSynthesisUtterance(document.getElementById('text').innerText);
u.lang=document.documentElement.lang;u.rate=0.9;u.onend=()=>{{on=false;document.getElementById('sp').textContent='▶ Read aloud';}};
s.speak(u);on=true;document.getElementById('sp').textContent='■ Stop';}}
</script></body></html>"""


def speak_to_file(text: str, out: Path, runner=subprocess.run) -> Path:
    """Spoken audio of the explanation: macOS `say`, or Piper when PIPER_VOICE points to a voice file."""
    plain = re.sub(r"[#*•`]", "", text)
    voice = os.environ.get("PIPER_VOICE")
    if voice and shutil.which("piper"):
        runner(["piper", "--model", voice, "--output_file", str(out.with_suffix(".wav"))], input=plain.encode(),
               check=True)
        return out.with_suffix(".wav")
    if shutil.which("say"):
        runner(["say", "-o", str(out.with_suffix(".aiff")), plain], check=True)
        return out.with_suffix(".aiff")
    raise RuntimeError("no voice found: on a Mac the built-in voice is used; elsewhere install Piper and set PIPER_VOICE")
