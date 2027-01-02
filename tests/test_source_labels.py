from pathlib import Path

import pytest

from instrum.inventory import SourceRecord, read_inventory
from instrum.source_labels import (
    NEGATIVE_LABEL,
    POSITIVE_LABEL,
    derive_source_labels,
    label_for_normalized_types,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
INVENTORY_PATH = REPO_ROOT / "data" / "medleydb2" / "inventory.tsv"


def _source(
    source_id: str,
    track_id: str,
    source_type: str,
    labels: tuple[str, ...] = (),
    *,
    mvp_included: bool = True,
) -> SourceRecord:
    return SourceRecord(
        schema_version="1",
        source_id=source_id,
        track_id=track_id,
        track_title="",
        primary_artist="",
        track_artist="",
        dataset_version="V1",
        metadata_version="1.2",
        source_type=source_type,
        stem_id="",
        filename="",
        instrument_labels=labels,
        component="",
        is_partial_mix=source_type == "partial_mix",
        mvp_included=mvp_included,
        excerpt=False,
        origin="",
        genre="",
        audio_status="available",
        audio_reason="",
    )


def test_label_threshold_counts_distinct_types():
    assert label_for_normalized_types([]) == NEGATIVE_LABEL
    assert label_for_normalized_types(["piano"]) == NEGATIVE_LABEL
    assert label_for_normalized_types(["piano", "piano"]) == NEGATIVE_LABEL
    assert label_for_normalized_types(["other"]) == NEGATIVE_LABEL
    assert label_for_normalized_types(["piano", "guitar"]) == POSITIVE_LABEL
    assert label_for_normalized_types(["piano", "other"]) == POSITIVE_LABEL


def test_stem_labels_follow_approved_normalization_examples():
    records = [
        _source("repeated", "repeated", "stem", ("piano", "piano")),
        _source(
            "guitar",
            "guitar",
            "stem",
            ("clean electric guitar", "distorted electric guitar"),
        ),
        _source(
            "multi", "multi", "stem", ("male singer", "vocalists")
        ),
        _source(
            "excluded",
            "excluded",
            "stem",
            ("Main System", "fx/processed sound", "scratches"),
        ),
        _source(
            "excluded_plus_piano",
            "excluded_plus_piano",
            "stem",
            ("Main System", "piano"),
        ),
        _source(
            "unknown_labels",
            "unknown_labels",
            "stem",
            ("unmapped one", "unmapped two", "Main System"),
        ),
        _source(
            "unknown_plus_piano",
            "unknown_plus_piano",
            "stem",
            ("piano", "unmapped"),
        ),
        _source(
            "section", "section", "stem", ("auxiliary percussion",)
        ),
    ]

    by_id = {item.source_id: item for item in derive_source_labels(records)}

    assert by_id["repeated"].normalized_types == frozenset({"piano"})
    assert by_id["repeated"].type_count == 1
    assert by_id["repeated"].label == NEGATIVE_LABEL
    assert by_id["guitar"].normalized_types == frozenset({"electric_guitar"})
    assert by_id["guitar"].label == NEGATIVE_LABEL
    assert by_id["multi"].normalized_types == frozenset(
        {"male_singer", "vocal_ensemble"}
    )
    assert by_id["multi"].label == POSITIVE_LABEL
    assert by_id["excluded"].normalized_types == frozenset()
    assert by_id["excluded"].label == NEGATIVE_LABEL
    assert by_id["excluded_plus_piano"].normalized_types == frozenset(
        {"piano"}
    )
    assert by_id["excluded_plus_piano"].label == NEGATIVE_LABEL
    assert by_id["unknown_labels"].normalized_types == frozenset({"other"})
    assert by_id["unknown_labels"].type_count == 1
    assert by_id["unknown_labels"].label == NEGATIVE_LABEL
    assert by_id["unknown_plus_piano"].normalized_types == frozenset(
        {"piano", "other"}
    )
    assert by_id["unknown_plus_piano"].label == POSITIVE_LABEL
    assert by_id["section"].normalized_types == frozenset(
        {"claps", "shaker", "tambourine"}
    )
    assert by_id["section"].label == POSITIVE_LABEL


def test_full_mixes_union_stem_types_and_keep_only_one_unique_type_negative():
    records = [
        _source("only_piano", "only_piano", "full_mix"),
        _source("only_piano_S01", "only_piano", "stem", ("piano",)),
        _source("only_piano_S02", "only_piano", "stem", ("piano",)),
        _source("only_guitar", "only_guitar", "full_mix"),
        _source(
            "only_guitar_S01",
            "only_guitar",
            "stem",
            ("clean electric guitar",),
        ),
        _source(
            "only_guitar_S02",
            "only_guitar",
            "stem",
            ("distorted electric guitar",),
        ),
        _source("multi", "multi", "full_mix"),
        _source("multi_S01", "multi", "stem", ("piano",)),
        _source("multi_S02", "multi", "stem", ("clean electric guitar",)),
        _source("multi_type_stem", "multi_type_stem", "full_mix"),
        _source(
            "multi_type_stem_S01",
            "multi_type_stem",
            "stem",
            ("male singer", "vocalists"),
        ),
        _source("unknown_stems", "unknown_stems", "full_mix"),
        _source("unknown_stems_S01", "unknown_stems", "stem", ("unknown a",)),
        _source("unknown_stems_S02", "unknown_stems", "stem", ("unknown b",)),
        _source("excluded_only", "excluded_only", "full_mix"),
        _source(
            "excluded_only_S01",
            "excluded_only",
            "stem",
            ("Main System",),
        ),
        _source("no_stems", "no_stems", "full_mix"),
        _source(
            "partial",
            "partial",
            "partial_mix",
            mvp_included=False,
        ),
    ]

    by_id = {item.source_id: item for item in derive_source_labels(records)}

    assert "partial" not in by_id
    assert by_id["only_piano"].normalized_types == frozenset({"piano"})
    assert by_id["only_piano"].label == NEGATIVE_LABEL
    assert by_id["only_guitar"].normalized_types == frozenset(
        {"electric_guitar"}
    )
    assert by_id["only_guitar"].label == NEGATIVE_LABEL
    assert by_id["multi"].normalized_types == frozenset(
        {"piano", "electric_guitar"}
    )
    assert by_id["multi"].label == POSITIVE_LABEL
    assert by_id["multi_type_stem"].normalized_types == frozenset(
        {"male_singer", "vocal_ensemble"}
    )
    assert by_id["multi_type_stem"].label == POSITIVE_LABEL
    assert by_id["unknown_stems"].normalized_types == frozenset({"other"})
    assert by_id["unknown_stems"].label == NEGATIVE_LABEL
    assert by_id["excluded_only"].normalized_types == frozenset()
    assert by_id["excluded_only"].label == NEGATIVE_LABEL
    assert by_id["no_stems"].normalized_types == frozenset()
    assert by_id["no_stems"].label == NEGATIVE_LABEL


def test_duplicate_source_ids_are_rejected():
    records = [
        _source("same", "same", "full_mix"),
        _source("same", "other", "stem", ("piano",)),
    ]
    with pytest.raises(ValueError, match="duplicate source_id"):
        derive_source_labels(records)


def test_committed_inventory_labels_preserve_track_and_source_associations():
    records = read_inventory(INVENTORY_PATH)
    labels = derive_source_labels(records)
    by_id = {item.source_id: item for item in labels}

    assert len(labels) == len(records) == 1480
    for record in records:
        item = by_id[record.source_id]
        assert item.track_id == record.track_id
        assert item.source_type == record.source_type
        assert item.type_count == len(item.normalized_types)
        assert item.label == label_for_normalized_types(item.normalized_types)

    counts = {(item.source_type, item.label): 0 for item in labels}
    for item in labels:
        counts[(item.source_type, item.label)] += 1
    assert counts == {
        ("stem", NEGATIVE_LABEL): 1236,
        ("stem", POSITIVE_LABEL): 48,
        ("full_mix", NEGATIVE_LABEL): 3,
        ("full_mix", POSITIVE_LABEL): 193,
    }
    assert by_id["AmarLal_Rest"].label == NEGATIVE_LABEL
    assert by_id["AlexanderRoss_GoodbyeBolero_STEM_07"].label == (
        POSITIVE_LABEL
    )
    assert by_id["AlexanderRoss_GoodbyeBolero"].normalized_types == (
        frozenset(
            {
                "acoustic_guitar",
                "drum_kit",
                "electric_bass",
                "electric_guitar",
                "french_horn",
                "harmonica",
                "male_singer",
                "trombone",
                "trumpet",
                "tuba",
                "viola",
            }
        )
    )
