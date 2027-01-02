"""Build and read the versioned MedleyDB 2.0 source inventory."""

import argparse
import csv
import hashlib
import json
import wave
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

import yaml

SCHEMA_VERSION = "1"
DATASET_VERSIONS = ("V1", "V2")
TRACKLIST_FILES = {
    "V1": "tracklist_v1.txt",
    "V2": "tracklist_v2.txt",
}
AUDIO_SUFFIXES = {".wav"}


@dataclass(frozen=True)
class SourceRecord:
    """One MedleyDB full mix, stem, or excluded partial mix."""

    schema_version: str
    source_id: str
    track_id: str
    track_title: str
    primary_artist: str
    track_artist: str
    dataset_version: str
    metadata_version: str
    source_type: str
    stem_id: str
    filename: str
    instrument_labels: tuple[str, ...]
    component: str
    is_partial_mix: bool
    mvp_included: bool
    excerpt: bool
    origin: str
    genre: str
    audio_status: str
    audio_reason: str


INVENTORY_COLUMNS = tuple(field.name for field in fields(SourceRecord))


def inspect_audio_file(path: Path) -> tuple[str, str]:
    """Return an availability status and reason for an audio file."""
    if not path.exists():
        return "unavailable", "missing_file"
    if not path.is_file():
        return "unreadable", "not_a_file"
    try:
        with wave.open(str(path), "rb") as audio:
            if audio.getnframes() <= 0:
                return "unreadable", "no_audio_frames"
    except (OSError, EOFError, wave.Error) as exc:
        return "unreadable", f"{type(exc).__name__}: {exc}"
    return "available", ""


def load_metadata(metadata_dir: Path, track_id: str) -> dict[str, Any]:
    """Load one MedleyDB metadata YAML document."""
    path = metadata_dir / f"{track_id}_METADATA.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"missing MedleyDB metadata for {track_id}: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"expected mapping in MedleyDB metadata: {path}")
    return data


def load_tracklist(path: Path) -> list[str]:
    """Load a MedleyDB tracklist, one track id per line."""
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_artist_index(path: Path) -> dict[str, str]:
    """Load the track-id-to-primary-artist mapping."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"expected mapping in artist index: {path}")
    return {str(track_id): str(artist) for track_id, artist in data.items()}


def build_inventory(
    medleydb_repo: Path,
    audio_root: Path | None = None,
    dataset_versions: Sequence[str] = DATASET_VERSIONS,
) -> list[SourceRecord]:
    """Build source records for the required MedleyDB dataset populations."""
    resources_dir = medleydb_repo / "medleydb" / "resources"
    metadata_dir = medleydb_repo / "medleydb" / "data" / "Metadata"
    artist_index = load_artist_index(resources_dir / "artist_index.json")

    records: list[SourceRecord] = []
    for dataset_version in dataset_versions:
        try:
            tracklist_file = TRACKLIST_FILES[dataset_version]
        except KeyError as exc:
            raise ValueError(f"unsupported dataset version: {dataset_version}") from exc

        track_ids = load_tracklist(resources_dir / tracklist_file)
        for track_id in track_ids:
            metadata = load_metadata(metadata_dir, track_id)
            primary_artist = artist_index.get(track_id, str(metadata.get("artist", "")))
            records.extend(
                _build_track_records(
                    track_id=track_id,
                    metadata=metadata,
                    primary_artist=primary_artist,
                    dataset_version=dataset_version,
                    audio_root=audio_root,
                )
            )
    return records


def summarize_inventory(records: Sequence[SourceRecord]) -> dict[str, Any]:
    """Summarize inventory counts by source, status, and version."""
    return {
        "sources": len(records),
        "tracks": len({record.track_id for record in records}),
        "primary_artists": len({record.primary_artist for record in records}),
        "by_source_type": _sorted_counts(record.source_type for record in records),
        "by_audio_status": _sorted_counts(record.audio_status for record in records),
        "by_dataset_version": _sorted_counts(
            record.dataset_version for record in records
        ),
        "mvp_included": sum(record.mvp_included for record in records),
        "mvp_excluded": sum(not record.mvp_included for record in records),
    }


def write_inventory(records: Iterable[SourceRecord], path: Path) -> None:
    """Write inventory records to a TSV artifact."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=INVENTORY_COLUMNS,
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        for record in records:
            writer.writerow(_serialize_record(record))


def read_inventory(path: Path) -> list[SourceRecord]:
    """Read inventory records from a TSV artifact."""
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if tuple(reader.fieldnames or ()) != INVENTORY_COLUMNS:
            raise ValueError(f"unexpected inventory columns in {path}")
        return [_deserialize_record(row) for row in reader]


def build_provenance(
    records: Sequence[SourceRecord],
    medleydb_repo: Path,
    audio_root: Path | None,
    source_repository: str,
    source_commit: str | None,
    dataset_versions: Sequence[str] = DATASET_VERSIONS,
) -> dict[str, Any]:
    """Build provenance metadata for an inventory generation."""
    resources_dir = medleydb_repo / "medleydb" / "resources"
    metadata_dir = medleydb_repo / "medleydb" / "data" / "Metadata"

    track_ids: list[str] = []
    resource_paths: list[Path] = [resources_dir / "artist_index.json"]
    for dataset_version in dataset_versions:
        tracklist_file = TRACKLIST_FILES[dataset_version]
        resource_paths.append(resources_dir / tracklist_file)
        track_ids.extend(load_tracklist(resources_dir / tracklist_file))

    metadata_paths = [
        metadata_dir / f"{track_id}_METADATA.yaml" for track_id in track_ids
    ]
    partial_mix_count = sum(
        record.source_type == "partial_mix" for record in records
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "source_repository": source_repository,
        "source_commit": source_commit or "unknown",
        "dataset_versions": list(dataset_versions),
        "metadata_file_count": len(metadata_paths),
        "metadata_sha256": _hash_files(medleydb_repo, metadata_paths),
        "resources_sha256": _hash_files(medleydb_repo, resource_paths),
        "audio_root": str(audio_root) if audio_root is not None else None,
        "population": summarize_inventory(records),
        "partial_mixes": {
            "mvp_policy": "excluded",
            "recorded_count": partial_mix_count,
            "note": (
                "MedleyDB 2.0 metadata defines full mixes and stems. Generated "
                "subset mixes are out of MVP scope; any partial-mix audio found "
                "under the audio root is recorded with source_type=partial_mix "
                "and mvp_included=false."
            ),
        },
    }


def _build_track_records(
    track_id: str,
    metadata: dict[str, Any],
    primary_artist: str,
    dataset_version: str,
    audio_root: Path | None,
) -> list[SourceRecord]:
    title = str(metadata.get("title") or "")
    track_artist = str(metadata.get("artist") or "")
    metadata_version = str(metadata.get("version") or "")
    excerpt = str(metadata.get("excerpt") or "").strip().lower() == "yes"
    origin = str(metadata.get("origin") or "")
    genre = str(metadata.get("genre") or "")
    stem_dir = str(metadata.get("stem_dir") or f"{track_id}_STEMS")

    mix_filename = metadata.get("mix_filename")
    if not isinstance(mix_filename, str) or not mix_filename:
        raise ValueError(f"missing mix_filename for track {track_id}")
    mix_relative = f"{track_id}/{mix_filename}"
    mix_status, mix_reason = _resolve_audio_status(audio_root, mix_relative)

    records = [
        SourceRecord(
            schema_version=SCHEMA_VERSION,
            source_id=track_id,
            track_id=track_id,
            track_title=title,
            primary_artist=primary_artist,
            track_artist=track_artist,
            dataset_version=dataset_version,
            metadata_version=metadata_version,
            source_type="full_mix",
            stem_id="",
            filename=mix_relative,
            instrument_labels=(),
            component="",
            is_partial_mix=False,
            mvp_included=True,
            excerpt=excerpt,
            origin=origin,
            genre=genre,
            audio_status=mix_status,
            audio_reason=mix_reason,
        )
    ]

    expected_paths = {mix_relative}
    stems = metadata.get("stems")
    if stems is not None and not isinstance(stems, dict):
        raise ValueError(f"expected mapping for stems in track {track_id}")
    for stem_id, stem in sorted((stems or {}).items()):
        if not isinstance(stem_id, str) or not isinstance(stem, dict):
            raise TypeError(f"invalid stem entry {stem_id!r} in track {track_id}")
        stem_filename = stem.get("filename")
        if not isinstance(stem_filename, str) or not stem_filename:
            raise ValueError(f"missing filename for {track_id} {stem_id}")
        stem_relative = f"{track_id}/{stem_dir}/{stem_filename}"
        expected_paths.add(stem_relative)
        status, reason = _resolve_audio_status(audio_root, stem_relative)
        stem_suffix = stem_id.removeprefix("S")
        records.append(
            SourceRecord(
                schema_version=SCHEMA_VERSION,
                source_id=f"{track_id}_STEM_{stem_suffix}",
                track_id=track_id,
                track_title=title,
                primary_artist=primary_artist,
                track_artist=track_artist,
                dataset_version=dataset_version,
                metadata_version=metadata_version,
                source_type="stem",
                stem_id=stem_id,
                filename=stem_relative,
                instrument_labels=_instrument_labels(stem.get("instrument")),
                component=str(stem.get("component") or ""),
                is_partial_mix=False,
                mvp_included=True,
                excerpt=excerpt,
                origin=origin,
                genre=genre,
                audio_status=status,
                audio_reason=reason,
            )
        )

    records.extend(
        _find_partial_mixes(
            track_id=track_id,
            metadata=metadata,
            primary_artist=primary_artist,
            dataset_version=dataset_version,
            audio_root=audio_root,
            expected_paths=expected_paths,
            template=records[0],
        )
    )
    return records


def _find_partial_mixes(
    track_id: str,
    metadata: dict[str, Any],
    primary_artist: str,
    dataset_version: str,
    audio_root: Path | None,
    expected_paths: set[str],
    template: SourceRecord,
) -> list[SourceRecord]:
    if audio_root is None:
        return []
    track_dir = audio_root / track_id
    if not track_dir.is_dir():
        return []

    raw_dir = str(metadata.get("raw_dir") or f"{track_id}_RAW")
    partial_records: list[SourceRecord] = []
    for path in sorted(track_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in AUDIO_SUFFIXES:
            continue
        relative_path = path.relative_to(audio_root).as_posix()
        if relative_path in expected_paths:
            continue
        if raw_dir in path.relative_to(track_dir).parts:
            continue
        name = path.name.lower()
        if "partial" not in name and ("mix" not in name or "stem" in name):
            continue
        status, reason = inspect_audio_file(path)
        partial_records.append(
            SourceRecord(
                schema_version=SCHEMA_VERSION,
                source_id=f"{track_id}::partial::{path.stem}",
                track_id=track_id,
                track_title=template.track_title,
                primary_artist=primary_artist,
                track_artist=template.track_artist,
                dataset_version=dataset_version,
                metadata_version=template.metadata_version,
                source_type="partial_mix",
                stem_id="",
                filename=relative_path,
                instrument_labels=(),
                component="",
                is_partial_mix=True,
                mvp_included=False,
                excerpt=template.excerpt,
                origin=template.origin,
                genre=template.genre,
                audio_status=status,
                audio_reason=reason,
            )
        )
    return partial_records


def _resolve_audio_status(
    audio_root: Path | None, relative_filename: str
) -> tuple[str, str]:
    if audio_root is None:
        return "unavailable", "audio_root_not_configured"
    if not audio_root.is_dir():
        return "unavailable", "audio_root_not_found"
    return inspect_audio_file(audio_root / relative_filename)


def _instrument_labels(value: object) -> tuple[str, ...]:
    if isinstance(value, list):
        return tuple(str(item) for item in value)
    if value is None or value == "":
        return ()
    return (str(value),)


def _sorted_counts(values: Iterable[str]) -> dict[str, int]:
    return dict(sorted(Counter(values).items()))


def _hash_files(root: Path, paths: Iterable[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _bool_text(value: bool) -> str:
    return "true" if value else "false"


def _parse_bool(value: str) -> bool:
    if value == "true":
        return True
    if value == "false":
        return False
    raise ValueError(f"invalid boolean value: {value!r}")


def _serialize_record(record: SourceRecord) -> dict[str, str]:
    row = asdict(record)
    row["instrument_labels"] = "|".join(record.instrument_labels)
    row["is_partial_mix"] = _bool_text(record.is_partial_mix)
    row["mvp_included"] = _bool_text(record.mvp_included)
    row["excerpt"] = _bool_text(record.excerpt)
    return {key: str(value) for key, value in row.items()}


def _deserialize_record(row: dict[str, str]) -> SourceRecord:
    labels_text = row["instrument_labels"]
    return SourceRecord(
        schema_version=row["schema_version"],
        source_id=row["source_id"],
        track_id=row["track_id"],
        track_title=row["track_title"],
        primary_artist=row["primary_artist"],
        track_artist=row["track_artist"],
        dataset_version=row["dataset_version"],
        metadata_version=row["metadata_version"],
        source_type=row["source_type"],
        stem_id=row["stem_id"],
        filename=row["filename"],
        instrument_labels=tuple(labels_text.split("|")) if labels_text else (),
        component=row["component"],
        is_partial_mix=_parse_bool(row["is_partial_mix"]),
        mvp_included=_parse_bool(row["mvp_included"]),
        excerpt=_parse_bool(row["excerpt"]),
        origin=row["origin"],
        genre=row["genre"],
        audio_status=row["audio_status"],
        audio_reason=row["audio_reason"],
    )


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--medleydb-repo",
        required=True,
        type=Path,
        help="Path to a checkout of github.com/marl/medleydb.",
    )
    parser.add_argument(
        "--audio-root",
        type=Path,
        default=None,
        help="Path to the MedleyDB Audio directory, when available.",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Path for the generated inventory TSV.",
    )
    parser.add_argument(
        "--provenance-output",
        type=Path,
        default=None,
        help="Optional path for the generated provenance JSON.",
    )
    parser.add_argument(
        "--source-commit",
        default=None,
        help="Upstream medleydb commit recorded in provenance.",
    )
    parser.add_argument(
        "--source-repository",
        default="https://github.com/marl/medleydb",
        help="Upstream medleydb repository recorded in provenance.",
    )
    parser.add_argument(
        "--dataset-versions",
        nargs="+",
        default=list(DATASET_VERSIONS),
        help="Dataset version tracklists to include (default: V1 V2).",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Generate the inventory artifact and optional provenance file."""
    args = _parse_args(argv)
    medleydb_repo = Path(args.medleydb_repo)
    audio_root = Path(args.audio_root) if args.audio_root is not None else None
    dataset_versions = tuple(args.dataset_versions)

    records = build_inventory(
        medleydb_repo=medleydb_repo,
        audio_root=audio_root,
        dataset_versions=dataset_versions,
    )
    write_inventory(records, Path(args.output))

    if args.provenance_output is not None:
        provenance = build_provenance(
            records=records,
            medleydb_repo=medleydb_repo,
            audio_root=audio_root,
            source_repository=args.source_repository,
            source_commit=args.source_commit,
            dataset_versions=dataset_versions,
        )
        provenance_path = Path(args.provenance_output)
        provenance_path.parent.mkdir(parents=True, exist_ok=True)
        provenance_path.write_text(
            json.dumps(provenance, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    summary = summarize_inventory(records)
    print(
        f"wrote {summary['sources']} sources across {summary['tracks']} tracks "
        f"to {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
