import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "readability_study"))
import readability_study as rs  # noqa: E402

ABS = (
    "Randomised controlled trials evaluating pharmacological interventions demonstrated heterogeneous "
    "effectiveness regarding cardiovascular morbidity, with considerable methodological limitations. "
)
PLS = "We found ten trials. The drugs may help the heart a little. The trials were small. "


def test_syllables_and_grades():
    assert rs.syllables("cat") == 1 and rs.syllables("cardiovascular") >= 5
    a, p = rs.measures(ABS * 3), rs.measures(PLS * 3)
    assert a["fk_grade"] > p["fk_grade"] + 5 and a["polysyllable_share"] > p["polysyllable_share"]


def test_run(tmp_path):
    df = pd.DataFrame(
        {"source": [ABS * (1 + i % 3) for i in range(60)], "target": [PLS * (1 + i % 2) for i in range(60)]}
    )
    res = rs.run({"train": df, "test": df.iloc[:30]}, str(tmp_path))
    assert res["summary"]["fk_grade"]["pls_lower_share"] == 1.0
    assert res["separability"]["all measures"]["auroc"] > 0.9
    rs.figure(str(tmp_path), str(tmp_path / "f.png"))
