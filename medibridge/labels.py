"""The medicines in a letter, checked against their official labels through the medical claim checker.

MediBridge finds the medicine lines (name, dose, how often) and passes the names to `medevidence interactions`
(the medical-claim-evidence-checking project, run as its own program). Its answer, sentences copied from DailyMed
labels for every pair, is added to the explanation with the pharmacist question. If the checker is not installed,
MediBridge says so and carries on.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional


def check(meds: List[Dict], cmd: Optional[str] = None, timeout: int = 180) -> Optional[str]:
    names = sorted({m["medicine"].split()[0] for m in meds})
    if len(names) < 2:
        return None
    exe = (cmd or os.environ.get("MEDEVIDENCE_CMD", "medevidence")).split()
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "interactions.md"
        try:
            r = subprocess.run([*exe, "interactions", *names, "--output", str(out)], capture_output=True, text=True,
                               timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if r.returncode != 0 or not out.exists():
            return None
        return out.read_text(encoding="utf-8").replace("# Medicine pairs", "# Your medicines: pairs", 1)
