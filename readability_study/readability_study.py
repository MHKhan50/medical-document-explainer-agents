"""Are plain-language summaries of medical evidence actually plain?

Data: Cochrane abstract / plain-language-summary pairs (Devaraj et al., NAACL 2021; GEM/cochrane-simplification,
CC BY 4.0): the technical abstract text and the matching part of the review's plain-language summary (PLS).

Measures, computed here without external packages:
  Flesch-Kincaid grade, SMOG grade, words per sentence, share of words with 3+ syllables, and the share of words
  outside a list of the most frequent English words (a jargon proxy; the list is built from the PLS side of the
  training split only, so it reflects lay medical writing).
Questions:
  1. How much plainer are the summaries than the abstracts, pair by pair?
  2. How many summaries still sit above common targets for patient material (US grade 8 and grade 12)?
  3. Can a reader tell the two apart from these measures alone (logistic regression, held-out test split)?
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections import Counter

import numpy as np
import pandas as pd

WORD = re.compile(r"[A-Za-z]+(?:['-][A-Za-z]+)*")
SENT = re.compile(r"[.!?]+(?:\s|$)")
TOP_WORDS = 3000
SEED = 0


# ---------------------------------------------------------------- data
def load() -> dict:
    """Return {split: DataFrame(source, target)}."""
    try:
        from datasets import load_dataset

        d = load_dataset("GEM/cochrane-simplification")
        return {k: d[k].to_pandas()[["source", "target"]] for k in d}
    except Exception as e:  # noqa: BLE001
        print("datasets load failed, using the parquet export:", e, flush=True)
    import urllib.request

    base = (
        "https://raw.githubusercontent.com/AshOlogn/Paragraph-level-Simplification-of-Medical-Texts/"
        "main/data/data-1024/{}.{}"
    )
    out = {}
    for split in ("train", "val", "test"):
        try:
            cols = {}
            for side in ("source", "target"):
                with urllib.request.urlopen(base.format(split, side), timeout=120) as r:
                    cols[side] = r.read().decode("utf-8").rstrip("\n").split("\n")
            assert len(cols["source"]) == len(cols["target"])
            out["validation" if split == "val" else split] = pd.DataFrame(cols)
        except Exception as e:  # noqa: BLE001
            print("no", split, "split:", e, flush=True)
    if not out:
        raise SystemExit("Cochrane data could not be downloaded")
    return out


# ---------------------------------------------------------------- measures
def syllables(word: str) -> int:
    w = word.lower()
    w = re.sub(r"e$", "", w) if len(w) > 3 and not w.endswith("le") else w
    groups = re.findall(r"[aeiouy]+", w)
    return max(1, len(groups))


def measures(text: str, common: set | None = None) -> dict:
    words = WORD.findall(text)
    n_w = max(1, len(words))
    n_s = max(1, len([s for s in SENT.split(text) if WORD.search(s)]))
    syl = [syllables(w) for w in words] or [1]
    poly = sum(1 for s in syl if s >= 3)
    fk = 0.39 * n_w / n_s + 11.8 * sum(syl) / n_w - 15.59
    smog = 1.043 * np.sqrt(poly * 30 / n_s) + 3.1291
    out = {
        "words": len(words),
        "words_per_sentence": n_w / n_s,
        "polysyllable_share": poly / n_w,
        "fk_grade": fk,
        "smog_grade": smog,
    }
    if common is not None:
        out["rare_word_share"] = sum(1 for w in words if w.lower() not in common) / n_w
    return out


def common_words(texts) -> set:
    c = Counter(w.lower() for t in texts for w in WORD.findall(t))
    return {w for w, _ in c.most_common(TOP_WORDS)}


def table(df: pd.DataFrame, common: set) -> pd.DataFrame:
    rows = []
    for i, (s, t) in enumerate(zip(df.source, df.target)):
        ms, mt = measures(s, common), measures(t, common)
        rows.append({"pair": i, **{f"abs_{k}": v for k, v in ms.items()}, **{f"pls_{k}": v for k, v in mt.items()}})
    return pd.DataFrame(rows)


FEATS = ["words_per_sentence", "polysyllable_share", "fk_grade", "smog_grade", "rare_word_share"]


def separability(train: pd.DataFrame, test: pd.DataFrame) -> dict:
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, roc_auc_score
    from sklearn.preprocessing import StandardScaler

    def xy(t):
        a = t[[f"abs_{f}" for f in FEATS]].to_numpy()
        b = t[[f"pls_{f}" for f in FEATS]].to_numpy()
        return np.vstack([a, b]), np.r_[np.ones(len(a)), np.zeros(len(b))]

    Xtr, ytr = xy(train)
    Xte, yte = xy(test)
    sc = StandardScaler().fit(Xtr)
    res = {}
    for name, cols in [
        ("all measures", list(range(len(FEATS)))),
        ("FK grade only", [FEATS.index("fk_grade")]),
        ("rare-word share only", [FEATS.index("rare_word_share")]),
    ]:
        m = LogisticRegression(max_iter=1000).fit(sc.transform(Xtr)[:, cols], ytr)
        p = m.predict_proba(sc.transform(Xte)[:, cols])[:, 1]
        res[name] = {"auroc": float(roc_auc_score(yte, p)), "accuracy": float(accuracy_score(yte, p > 0.5))}
    return res


def run(splits: dict, out: str) -> dict:
    os.makedirs(out, exist_ok=True)
    train_key = "train" if "train" in splits else next(iter(splits))
    test_key = "test" if "test" in splits else ("validation" if "validation" in splits else train_key)
    common = common_words(splits[train_key].target)
    tr, te = table(splits[train_key], common), table(splits[test_key], common)
    te.to_csv(os.path.join(out, "test_pairs_measures.csv"), index=False)
    res = {"pairs": {k: int(len(v)) for k, v in splits.items()}, "test_split": test_key, "summary": {}}
    for f in FEATS + ["words"]:
        a, b = te[f"abs_{f}"], te[f"pls_{f}"]
        res["summary"][f] = {
            "abstract_median": float(a.median()),
            "pls_median": float(b.median()),
            "pls_lower_share": float((b < a).mean()),
        }
    for g in (8, 10, 12):
        res["summary"][f"pls_fk_above_{g}"] = float((te.pls_fk_grade > g).mean())
        res["summary"][f"abs_fk_above_{g}"] = float((te.abs_fk_grade > g).mean())
    res["separability"] = separability(tr, te)
    with open(os.path.join(out, "summary.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    s = res["summary"]
    print(
        f"FK grade median: abstract {s['fk_grade']['abstract_median']:.1f}, PLS {s['fk_grade']['pls_median']:.1f}; "
        f"PLS above grade 8: {s['pls_fk_above_8']:.0%}, above 12: {s['pls_fk_above_12']:.0%}",
        flush=True,
    )
    print("separability", res["separability"], flush=True)
    return res


def figure(out: str, path: str):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    te = pd.read_csv(os.path.join(out, "test_pairs_measures.csv"))
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    bins = np.linspace(0, 30, 31)
    ax[0].hist(te.abs_fk_grade.clip(0, 30), bins, color="#1f5fbf", alpha=0.8, label="Technical abstract")
    ax[0].hist(te.pls_fk_grade.clip(0, 30), bins, color="#f2c12e", alpha=0.8, label="Plain-language summary")
    for g, c in ((8, "#7cc47c"), (12, "#d62728")):
        ax[0].axvline(g, color=c, lw=2, ls="--", label=f"US grade {g}")
    ax[0].set_xlabel("Flesch-Kincaid grade")
    ax[0].set_ylabel("Texts")
    ax[0].legend(frameon=False, fontsize=8)
    ax[0].set_title("Reading grade of each text")
    ax[1].scatter(te.abs_fk_grade.clip(0, 30), te.pls_fk_grade.clip(0, 30), s=8, color="#1f5fbf", alpha=0.5)
    ax[1].plot([0, 30], [0, 30], color="#d62728", lw=1.5, label="Summary as hard as abstract")
    ax[1].set_xlabel("Abstract grade")
    ax[1].set_ylabel("Summary grade")
    ax[1].legend(frameon=False, fontsize=8)
    ax[1].set_title("Pairs: points above the line got harder")
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="readability_study/results")
    a = ap.parse_args()
    splits = load()
    print({k: len(v) for k, v in splits.items()}, flush=True)
    run(splits, a.out)
    figure(a.out, os.path.join(a.out, "readability.png"))


if __name__ == "__main__":
    main()
