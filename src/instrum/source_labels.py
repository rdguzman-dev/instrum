"""Derive stem and full-mix source labels from normalized instrument types."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from instrum.instrument_types import normalize_stem_labels, read_type_table
from instrum.inventory import SourceRecord

NEGATIVE_LABEL = 0
POSITIVE_LABEL = 1
MIN_POSITIVE_TYPES = 2
_LABELED_SOURCE_TYPES = frozenset({"stem", "full_mix"})


@dataclass(frozen=True)
class SourceLabel:
    """Source-derived label and identity for one stem or full mix."""

    source_id: str
    track_id: str
    source_type: str
    normalized_types: frozenset[str]
    label: int

    @property
    def type_count(self) -> int:
        return len(self.normalized_types)


def label_for_normalized_types(normalized_types: Iterable[str]) -> int:
    """Return a positive label for two or more distinct normalized types."""
    if len(set(normalized_types)) >= MIN_POSITIVE_TYPES:
        return POSITIVE_LABEL
    return NEGATIVE_LABEL


def derive_source_labels(
    records: Sequence[SourceRecord],
    table: Mapping[str, frozenset[str]] | None = None,
) -> list[SourceLabel]:
    """Derive labels for all included stems and full mixes in `records`.

    Stem types come from the approved normalization table. Full-mix types are
    the union of their stems' normalized types, so repeated types count once
    while each stem still collapses unmapped labels to one `other` type. The
    full-mix `label` is the source-derived starting label that clip labeling
    inherits until programmatic solo annotations override it.
    """
    rules = table if table is not None else read_type_table()
    included = [
        record
        for record in records
        if record.mvp_included and record.source_type in _LABELED_SOURCE_TYPES
    ]

    seen_source_ids: set[str] = set()
    stem_types_by_source: dict[str, frozenset[str]] = {}
    stem_types_by_track: dict[str, set[str]] = {}
    for record in included:
        if record.source_id in seen_source_ids:
            raise ValueError(f"duplicate source_id: {record.source_id!r}")
        seen_source_ids.add(record.source_id)
        if record.source_type != "stem":
            continue
        types = normalize_stem_labels(record.instrument_labels, rules)
        stem_types_by_source[record.source_id] = types
        stem_types_by_track.setdefault(record.track_id, set()).update(types)

    labels: list[SourceLabel] = []
    for record in included:
        if record.source_type == "stem":
            types = stem_types_by_source[record.source_id]
        else:
            types = frozenset(stem_types_by_track.get(record.track_id, set()))
        labels.append(
            SourceLabel(
                source_id=record.source_id,
                track_id=record.track_id,
                source_type=record.source_type,
                normalized_types=types,
                label=label_for_normalized_types(types),
            )
        )
    return labels
