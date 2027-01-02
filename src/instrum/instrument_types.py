"""Normalize MedleyDB instrument labels into versioned instrument type sets."""

import csv
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

TABLE_VERSION = "1"
UNKNOWN_TYPE = "other"
DEFAULT_TABLE_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "instrument_types"
    / f"v{TABLE_VERSION}.tsv"
)
TABLE_COLUMNS = ("raw_label", "normalized_types", "notes")


@dataclass(frozen=True)
class InstrumentTypeRule:
    """One MedleyDB raw instrument label and its normalized type set."""

    raw_label: str
    normalized_types: frozenset[str]
    notes: str


def read_type_table(path: Path = DEFAULT_TABLE_PATH) -> dict[str, frozenset[str]]:
    """Read a versioned instrument-type normalization table."""
    table: dict[str, frozenset[str]] = {}
    for rule in read_type_rules(path):
        if rule.raw_label in table:
            raise ValueError(
                f"duplicate raw label {rule.raw_label!r} in {path}"
            )
        if not rule.normalized_types:
            raise ValueError(
                f"empty normalized type set for {rule.raw_label!r}"
            )
        table[rule.raw_label] = rule.normalized_types
    return table


def read_type_rules(path: Path = DEFAULT_TABLE_PATH) -> list[InstrumentTypeRule]:
    """Read instrument-type rules with their rationale notes."""
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if tuple(reader.fieldnames or ()) != TABLE_COLUMNS:
            raise ValueError(f"unexpected instrument type columns in {path}")
        return [
            InstrumentTypeRule(
                raw_label=row["raw_label"],
                normalized_types=frozenset(
                    value
                    for value in row["normalized_types"].split("|")
                    if value
                ),
                notes=row["notes"],
            )
            for row in reader
        ]


def normalize_stem_labels(
    labels: Iterable[str],
    table: Mapping[str, frozenset[str]] | None = None,
) -> frozenset[str]:
    """Return one normalized type set for a stem's MedleyDB labels.

    Unmapped labels contribute a single shared `other` type, so a stem can
    never accumulate more than one unknown/other type.
    """
    rules = table if table is not None else read_type_table()
    normalized: set[str] = set()
    for label in labels:
        normalized.update(rules.get(label, frozenset({UNKNOWN_TYPE})))
    return frozenset(normalized)


def count_normalized_types(
    labels: Iterable[str],
    table: Mapping[str, frozenset[str]] | None = None,
) -> int:
    """Count distinct normalized instrument types for one stem."""
    return len(normalize_stem_labels(labels, table))

