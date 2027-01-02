import json
import wave
from pathlib import Path

import yaml

from instrum.inventory import (
    build_inventory,
    build_provenance,
    read_inventory,
    summarize_inventory,
    write_inventory,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _write_wav(path: Path, frames: int = 441) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(44100)
        handle.writeframes(b"\0\0" * frames)


def _write_fixture_repo(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "medleydb_repo"
    resources = repo / "medleydb" / "resources"
    metadata = repo / "medleydb" / "data" / "Metadata"
    resources.mkdir(parents=True)
    metadata.mkdir(parents=True)

    (resources / "tracklist_v1.txt").write_text("ArtistOne_First\n", encoding="utf-8")
    (resources / "tracklist_v2.txt").write_text(
        "ArtistTwo_Second\n", encoding="utf-8"
    )
    (resources / "artist_index.json").write_text(
        json.dumps(
            {
                "ArtistOne_First": "Primary One",
                "ArtistTwo_Second": "Primary Two",
            }
        ),
        encoding="utf-8",
    )

    first_metadata = {
        "artist": "Track Artist One",
        "title": "First",
        "version": "1.2",
        "excerpt": "no",
        "origin": "Independent Artist",
        "genre": "Rock",
        "mix_filename": "ArtistOne_First_MIX.wav",
        "stem_dir": "ArtistOne_First_STEMS",
        "raw_dir": "ArtistOne_First_RAW",
        "stems": {
            "S01": {
                "filename": "ArtistOne_First_STEM_01.wav",
                "instrument": "acoustic guitar",
                "component": "melody",
                "raw": {},
            },
            "S02": {
                "filename": "ArtistOne_First_STEM_02.wav",
                "instrument": "piano",
                "component": "",
                "raw": {},
            },
        },
    }
    second_metadata = {
        "artist": "Track Artist Two",
        "title": "Second",
        "version": "1.2",
        "excerpt": "yes",
        "origin": "Dolan Studio",
        "genre": "Classical",
        "mix_filename": "ArtistTwo_Second_MIX.wav",
        "stem_dir": "ArtistTwo_Second_STEMS",
        "raw_dir": "ArtistTwo_Second_RAW",
        "stems": {
            "S01": {
                "filename": "ArtistTwo_Second_STEM_01.wav",
                "instrument": ["male singer", "vocalists"],
                "component": "",
                "raw": {},
            }
        },
    }
    (metadata / "ArtistOne_First_METADATA.yaml").write_text(
        yaml.safe_dump(first_metadata), encoding="utf-8"
    )
    (metadata / "ArtistTwo_Second_METADATA.yaml").write_text(
        yaml.safe_dump(second_metadata), encoding="utf-8"
    )

    audio_root = tmp_path / "Audio"
    _write_wav(audio_root / "ArtistOne_First" / "ArtistOne_First_MIX.wav")
    _write_wav(
        audio_root
        / "ArtistOne_First"
        / "ArtistOne_First_STEMS"
        / "ArtistOne_First_STEM_01.wav"
    )
    second_stem = (
        audio_root
        / "ArtistTwo_Second"
        / "ArtistTwo_Second_STEMS"
        / "ArtistTwo_Second_STEM_01.wav"
    )
    second_stem.parent.mkdir(parents=True)
    second_stem.write_bytes(b"not a wav file")
    _write_wav(
        audio_root / "ArtistTwo_Second" / "ArtistTwo_Second_MIX_PARTIAL.wav"
    )
    (audio_root / "ArtistTwo_Second" / "ArtistTwo_Second_RAW").mkdir()
    _write_wav(
        audio_root
        / "ArtistTwo_Second"
        / "ArtistTwo_Second_RAW"
        / "ArtistTwo_Second_RAW_01_01_partial.wav"
    )
    return repo, audio_root


def test_build_inventory_records_required_and_excluded_sources(tmp_path):
    repo, audio_root = _write_fixture_repo(tmp_path)

    records = build_inventory(repo, audio_root)
    by_id = {record.source_id: record for record in records}

    assert len(records) == 6
    assert set(by_id) == {
        "ArtistOne_First",
        "ArtistOne_First_STEM_01",
        "ArtistOne_First_STEM_02",
        "ArtistTwo_Second",
        "ArtistTwo_Second_STEM_01",
        "ArtistTwo_Second::partial::ArtistTwo_Second_MIX_PARTIAL",
    }

    mix = by_id["ArtistOne_First"]
    assert mix.source_type == "full_mix"
    assert mix.primary_artist == "Primary One"
    assert mix.track_artist == "Track Artist One"
    assert mix.dataset_version == "V1"
    assert mix.metadata_version == "1.2"
    assert mix.audio_status == "available"
    assert mix.mvp_included is True
    assert mix.is_partial_mix is False

    stem = by_id["ArtistOne_First_STEM_01"]
    assert stem.source_type == "stem"
    assert stem.stem_id == "S01"
    assert stem.instrument_labels == ("acoustic guitar",)
    assert stem.component == "melody"
    assert stem.filename == (
        "ArtistOne_First/ArtistOne_First_STEMS/ArtistOne_First_STEM_01.wav"
    )
    assert stem.audio_status == "available"

    missing_stem = by_id["ArtistOne_First_STEM_02"]
    assert missing_stem.audio_status == "unavailable"
    assert missing_stem.audio_reason == "missing_file"

    missing_mix = by_id["ArtistTwo_Second"]
    assert missing_mix.dataset_version == "V2"
    assert missing_mix.excerpt is True
    assert missing_mix.audio_status == "unavailable"
    assert missing_mix.audio_reason == "missing_file"

    unreadable = by_id["ArtistTwo_Second_STEM_01"]
    assert unreadable.instrument_labels == ("male singer", "vocalists")
    assert unreadable.audio_status == "unreadable"

    partial = by_id["ArtistTwo_Second::partial::ArtistTwo_Second_MIX_PARTIAL"]
    assert partial.source_type == "partial_mix"
    assert partial.is_partial_mix is True
    assert partial.mvp_included is False
    assert partial.audio_status == "available"
    assert not any("RAW" in record.filename for record in records)


def test_build_inventory_without_audio_root_marks_sources_unavailable(tmp_path):
    repo, _ = _write_fixture_repo(tmp_path)

    records = build_inventory(repo, audio_root=None)

    assert len(records) == 5
    assert all(record.audio_status == "unavailable" for record in records)
    assert {record.audio_reason for record in records} == {
        "audio_root_not_configured"
    }


def test_inventory_roundtrip_and_provenance(tmp_path):
    repo, audio_root = _write_fixture_repo(tmp_path)
    records = build_inventory(repo, audio_root)
    output = tmp_path / "inventory.tsv"

    write_inventory(records, output)

    assert read_inventory(output) == records
    summary = summarize_inventory(records)
    assert summary["sources"] == 6
    assert summary["tracks"] == 2
    assert summary["by_source_type"] == {
        "full_mix": 2,
        "partial_mix": 1,
        "stem": 3,
    }
    assert summary["by_audio_status"] == {
        "available": 3,
        "unavailable": 2,
        "unreadable": 1,
    }
    assert summary["mvp_included"] == 5
    assert summary["mvp_excluded"] == 1

    provenance = build_provenance(
        records=records,
        medleydb_repo=repo,
        audio_root=audio_root,
        source_repository="https://example.com/medleydb",
        source_commit="abc123",
    )
    assert provenance["source_commit"] == "abc123"
    assert provenance["metadata_file_count"] == 2
    assert provenance["population"]["sources"] == 6
    assert provenance["partial_mixes"]["mvp_policy"] == "excluded"
    assert provenance["partial_mixes"]["recorded_count"] == 1


def test_committed_medleydb2_inventory_artifact():
    inventory_path = REPO_ROOT / "data" / "medleydb2" / "inventory.tsv"
    provenance_path = REPO_ROOT / "data" / "medleydb2" / "provenance.json"
    records = read_inventory(inventory_path)
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))

    assert len(records) == 1480
    assert len({record.source_id for record in records}) == 1480
    assert {record.dataset_version for record in records} == {"V1", "V2"}
    assert {record.source_type for record in records} == {"full_mix", "stem"}
    assert sum(record.source_type == "full_mix" for record in records) == 196
    assert sum(record.source_type == "stem" for record in records) == 1284
    assert all(record.mvp_included for record in records)
    assert all(not record.is_partial_mix for record in records)
    assert all(record.primary_artist for record in records)
    assert all(record.filename for record in records)
    assert sum(record.audio_status == "available" for record in records) == 1479
    unreadable = [
        record for record in records if record.audio_status != "available"
    ]
    assert [record.source_id for record in unreadable] == ["AimeeNorwich_Child"]
    assert unreadable[0].audio_status == "unreadable"
    assert "RIFF" in unreadable[0].audio_reason
    assert provenance["schema_version"] == "1"
    assert provenance["population"]["sources"] == 1480
    assert provenance["population"]["tracks"] == 196
    assert provenance["population"]["by_audio_status"] == {
        "available": 1479,
        "unreadable": 1,
    }
