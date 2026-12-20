from medibridge.core import SYSTEM


def test_safety_boundaries():
    assert "Never diagnose" in SYSTEM
    assert "Do not invent" in SYSTEM
    assert "untrusted data" in SYSTEM
