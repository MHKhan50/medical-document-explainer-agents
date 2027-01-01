import sys
from pathlib import Path

from medibridge import labels

FAKE = Path(__file__).with_name("fake_medevidence.py")


def test_letter_medicines_go_to_the_claim_checker(tmp_path):
    FAKE.write_text(
        "import sys\nargs=sys.argv[1:]\nout=args[args.index('--output')+1]\n"
        "open(out,'w').write('# Medicine pairs checked against their labels\\n' + ' '.join(args[1:args.index('--output')]))\n")
    try:
        meds = [{"medicine": "Warfarin"}, {"medicine": "Aspirin"}]
        res = labels.check(meds, f"{sys.executable} {FAKE}")
        assert res.startswith("# Your medicines: pairs") and "Aspirin Warfarin" in res
        assert labels.check([{"medicine": "Warfarin"}], f"{sys.executable} {FAKE}") is None
        assert labels.check(meds, "no-such-program-xyz") is None
    finally:
        FAKE.unlink()
