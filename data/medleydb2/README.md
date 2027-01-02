# MedleyDB 2.0 source inventory

`inventory.tsv` is the versioned MVP Phase 1 source inventory for MedleyDB 2.0.
It covers the released `V1` and `V2` tracklists: 196 tracks, 196 full mixes, and
1,284 individual stems (1,480 required sources). Upstream `EXTRA` (Mogg) and
`BACH10` tracks are outside the MedleyDB 2.0 release population and are not
included.

`provenance.json` records the upstream metadata repository and commit, metadata
and resource checksums, population counts, and the partial-mix policy.

## Schema

The TSV has one row per source with `schema_version` `1`:

- `source_id`: stable source identifier (`<track_id>` for a full mix,
  `<track_id>_STEM_<NN>` for a stem, or a partial-mix path identifier).
- `track_id`, `track_title`: MedleyDB track identity and title.
- `primary_artist`: upstream `artist_index.json` primary artist used for
  artist-grouped splits.
- `track_artist`: artist string from the track metadata.
- `dataset_version`: `V1` or `V2`; `metadata_version` is the metadata YAML version.
- `source_type`: `full_mix`, `stem`, or `partial_mix`.
- `stem_id`: `S01`, etc. for stems; empty for mixes.
- `filename`: path relative to the MedleyDB `Audio` root.
- `instrument_labels`: pipe-separated MedleyDB stem labels (empty for mixes).
- `component`: MedleyDB stem component such as `melody` or `bass`.
- `is_partial_mix`, `mvp_included`, `excerpt`: boolean flags.
- `origin`, `genre`: MedleyDB provenance metadata.
- `audio_status`: `available`, `unavailable`, or `unreadable`.
- `audio_reason`: machine-readable reason for a non-available status.

## Partial mixes

The MedleyDB 2.0 metadata defines full mixes and individual stems. Generated
subset ("partial") mixes are excluded from the MVP; any partial-mix audio file
discovered under the audio root is still explicitly recorded with
`source_type=partial_mix`, `is_partial_mix=true`, and `mvp_included=false`
rather than dropped.

## Audio availability

All 1,480 required audio files were verified against the released
`MedleyDB_V1.tar.gz` and `MedleyDB_V2.tar.gz` archives. Of these, 1,479 are
readable WAV files. `AimeeNorwich_Child/AimeeNorwich_Child_MIX.wav` is recorded
as `unreadable` because it contains M4A data despite its `.wav` extension.

To regenerate the artifact against an extracted audio tree, use:

```bash
uv run python -m instrum.inventory \
  --medleydb-repo /path/to/medleydb \
  --audio-root /path/to/MedleyDB/Audio \
  --output data/medleydb2/inventory.tsv \
  --provenance-output data/medleydb2/provenance.json \
  --source-commit 537bb7bad0601fc58e4fff8404f71658b86ef60e
```
