from shared.mods import describe_build, fingerprint, normalize_stat, unknown_values

PRIMS = {"arrow": "Speed", "triangle": "Crit Damage", "circle": "Health", "cross": "Potency"}


def test_fingerprint_ignores_set_order():
    assert fingerprint(["Offense", "Potency"], PRIMS) == fingerprint(["Potency", "Offense"], PRIMS)


def test_fingerprint_keeps_duplicate_sets():
    # "Double Crit Chance + Potency" is a different build from "Crit Chance + Potency"
    assert fingerprint(["Crit Chance", "Crit Chance", "Potency"], PRIMS) != \
        fingerprint(["Crit Chance", "Potency"], PRIMS)


def test_fingerprint_detects_primary_change():
    assert fingerprint(["Speed"], PRIMS) != fingerprint(["Speed"], {**PRIMS, "cross": "Tenacity"})


def test_fingerprint_ignores_extra_slots():
    assert fingerprint(["Speed"], {**PRIMS, "square": "Offense"}) == fingerprint(["Speed"], PRIMS)


def test_fingerprint_incomplete_is_none():
    assert fingerprint(None, PRIMS) is None
    assert fingerprint([], PRIMS) is None
    assert fingerprint(["Speed"], None) is None
    assert fingerprint(["Speed"], {**PRIMS, "cross": None}) is None
    assert fingerprint(["Speed"], {k: v for k, v in PRIMS.items() if k != "circle"}) is None


def test_normalize_stat():
    assert normalize_stat("Critical Damage") == "Crit Damage"
    assert normalize_stat(" Speed ") == "Speed"
    assert normalize_stat(None) is None


def test_unknown_values():
    assert unknown_values(["Speed", "Health"], PRIMS) == []
    assert unknown_values(["Lightsaber"], {**PRIMS, "circle": "Speed"}) == \
        ["set 'Lightsaber'", "circle primary 'Speed'"]


def test_describe_build():
    assert describe_build(["Offense", "Potency"], PRIMS) == \
        "Offense+Potency [Speed/Crit Damage/Health/Potency]"
    assert describe_build(None, None) == "(no build)"
