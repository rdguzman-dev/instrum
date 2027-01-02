import csv
import hashlib
import json
from pathlib import Path

from instrum.instrument_types import (
    DEFAULT_TABLE_PATH,
    TABLE_VERSION,
    UNKNOWN_TYPE,
    count_normalized_types,
    normalize_stem_labels,
    read_type_rules,
    read_type_table,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
INVENTORY_PATH = REPO_ROOT / "data" / "medleydb2" / "inventory.tsv"
APPROVAL_PATH = REPO_ROOT / "data" / "instrument_types" / "approval.json"


def _inventory_labels() -> set[str]:
    labels: set[str] = set()
    with INVENTORY_PATH.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            if row["source_type"] != "stem":
                continue
            labels.update(
                label for label in row["instrument_labels"].split("|") if label
            )
    return labels


def test_versioned_table_covers_every_inventory_label():
    rules = read_type_rules()
    table = read_type_table()
    raw_labels = [rule.raw_label for rule in rules]

    assert TABLE_VERSION == "1"
    assert DEFAULT_TABLE_PATH.name == "v1.tsv"
    assert len(raw_labels) == len(set(raw_labels))
    assert set(raw_labels) >= _inventory_labels()
    assert {
        rule.raw_label for rule in rules if not rule.normalized_types
    } == {"Main System", "fx/processed sound", "scratches"}
    assert table == {rule.raw_label: rule.normalized_types for rule in rules}


def test_guitar_and_drum_types_are_separated():
    table = read_type_table()

    assert table["acoustic guitar"] == frozenset({"acoustic_guitar"})
    assert table["clean electric guitar"] == frozenset({"electric_guitar"})
    assert table["distorted electric guitar"] == frozenset({"electric_guitar"})

    assert table["drum set"] == frozenset({"drum_kit"})
    assert table["drum machine"] == frozenset({"drum_machine"})
    assert table["drums"] == frozenset({"drums"})
    assert table["drums"] not in {
        table["drum set"],
        table["drum machine"],
    }
    assert len(table["auxiliary percussion"]) >= 2
    assert "drums" not in table["auxiliary percussion"]


def test_sections_percussion_and_idiophones_follow_approved_cardinality():
    table = read_type_table()

    for raw_label in (
        "auxiliary percussion",
        "string section",
        "brass section",
        "horn section",
    ):
        assert len(table[raw_label]) >= 2

    single_instrument_sections = {
        "cello section": "cello",
        "clarinet section": "clarinet",
        "flute section": "flute",
        "french horn section": "french_horn",
        "trombone section": "trombone",
        "trumpet section": "trumpet",
        "viola section": "viola",
        "violin section": "violin",
    }
    for raw_label, normalized_type in single_instrument_sections.items():
        assert table[raw_label] == frozenset({normalized_type})

    individual_percussion = (
        "bass drum",
        "bongo",
        "castanet",
        "chimes",
        "claps",
        "cymbal",
        "darbuka",
        "doumbek",
        "glockenspiel",
        "gong",
        "kick drum",
        "shaker",
        "snare drum",
        "tabla",
        "tambourine",
        "timpani",
        "toms",
        "vibraphone",
    )
    for raw_label in individual_percussion:
        assert len(table[raw_label]) == 1


def test_vocal_labels_and_repeated_or_multi_type_examples():
    table = read_type_table()

    assert table["vocalists"] == frozenset({"vocal_ensemble"})
    assert table["choir"] == table["vocalists"]
    individual_vocals = {
        "female singer",
        "male singer",
        "male rapper",
        "male speaker",
    }
    for raw_label in individual_vocals:
        assert len(table[raw_label]) == 1
        assert "vocal_ensemble" not in table[raw_label]

    assert normalize_stem_labels(["piano", "piano"], table) == frozenset(
        {"piano"}
    )
    assert normalize_stem_labels(
        ["clean electric guitar", "distorted electric guitar"], table
    ) == frozenset({"electric_guitar"})
    assert normalize_stem_labels(["male singer", "vocalists"], table) == (
        frozenset({"male_singer", "vocal_ensemble"})
    )
    assert count_normalized_types(["piano", "piano"], table) == 1
    assert count_normalized_types(["male singer", "vocalists"], table) == 2


def test_non_instrument_labels_are_excluded_from_type_counting():
    table = read_type_table()

    for raw_label in ("fx/processed sound", "Main System", "scratches"):
        assert table[raw_label] == frozenset()
        assert normalize_stem_labels([raw_label], table) == frozenset()
        assert count_normalized_types([raw_label], table) == 0
    assert normalize_stem_labels(
        ["fx/processed sound", "clean electric guitar"], table
    ) == frozenset({"electric_guitar"})
    assert normalize_stem_labels(["Main System", "piano"], table) == frozenset(
        {"piano"}
    )
    assert normalize_stem_labels(
        ["scratches", "drum kit", "male speaker", "sampler"], table
    ) == frozenset({"drum_kit", "male_speaker", "sampler"})


def test_unknown_labels_contribute_one_other_type():
    table = read_type_table()

    assert normalize_stem_labels([], table) == frozenset()
    assert normalize_stem_labels(["unmapped instrument"], table) == frozenset(
        {UNKNOWN_TYPE}
    )
    assert normalize_stem_labels(
        ["unmapped one", "unmapped two", "Main System"], table
    ) == frozenset({UNKNOWN_TYPE})
    assert normalize_stem_labels(["piano", "unmapped", "Main System"], table) == (
        frozenset({"piano", UNKNOWN_TYPE})
    )


def test_approval_record_is_explicit_versioned_and_predates_training():
    approval = json.loads(APPROVAL_PATH.read_text(encoding="utf-8"))
    table_path = APPROVAL_PATH.parent / approval["table_file"]

    assert approval["status"] == "approved"
    assert approval["approved_by"]
    assert approval["approved_on"]
    assert approval["before_training"] is True
    assert approval["training_runs_at_approval"] == 0
    assert approval["table_version"] == TABLE_VERSION
    assert approval["schema_version"] == TABLE_VERSION
    assert approval["table_sha256"] == hashlib.sha256(
        table_path.read_bytes()
    ).hexdigest()
    assert "Main System" in approval["decisions"]["main_system"]
    assert "excluded" in approval["decisions"]["main_system"]
    assert set(approval["decisions"]["excluded_labels"]) == {
        "Main System",
        "fx/processed sound",
        "scratches",
    }
