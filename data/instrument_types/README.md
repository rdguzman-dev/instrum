# Instrument-type normalization table

`v1.tsv` is the versioned MedleyDB-label-to-normalized-type-set table required
before source labels, clip labels, and training runs. It maps every instrument
label used by the committed MedleyDB 2.0 inventory to a normalized instrument
type set, or marks non-instrument labels as excluded from counting.

## Table format

The TSV has one row per raw label:

- `raw_label`: exact MedleyDB instrument or component label.
- `normalized_types`: pipe-separated normalized types; repeated ordinary types
  are counted once per stem. An empty cell explicitly excludes the label from
  normalized type counting.
- `notes`: why a label is grouped, aliased, excluded, or mapped to `other`.

`v1.tsv` also includes the explicit aliases `choir` (maps like `vocalists`) and
`drum kit` (maps like `drum set`), plus the MedleyDB component label `drums`.
Any unlisted label contributes exactly one `other` type to its stem, so a stem
can never have more than one unknown/other type.

## Normalization rules

- Acoustic and electric guitars are separate types: `acoustic guitar` maps to
  `acoustic_guitar`, while `clean electric guitar` and
  `distorted electric guitar` both map to `electric_guitar`.
- The component `drums` stays distinct from `drum_kit`, `drum_machine`, and
  `auxiliary_percussion`.
- `auxiliary percussion` maps to three concrete percussion types (`claps`,
  `shaker`, `tambourine`), so it has cardinality at least two.
- `string section`, `brass section`, and `horn section` map to at least two
  concrete instrument types. Sections naming one instrument (`cello section`,
  `clarinet section`, `flute section`, `french horn section`,
  `trombone section`, `trumpet section`, `violin section`, and
  `viola section`) map to one type.
- Remaining percussion and idiophone labels map to their own individual types.
- `vocalists` and `choir` map to the single type `vocal_ensemble`, while
  `female singer`, `male singer`, `male rapper`, and `male speaker` remain
  separate individual vocal types.
- `fx/processed sound`, `Main System`, and `scratches` are not instruments
  and are excluded from normalized type counting: their stems contribute no
  normalized type.
- `Main System` is a capture-system label; it is excluded rather than mapped to
  `other` or ignored implicitly.
- Any unmapped label still falls back to the single type `other`.

## Approval record

`approval.json` is the versioned approval record for `v1.tsv`. It records the
developer decision, the `Main System` rule, the table checksum, and that
approval predates any training runs. The focused tests in
`tests/test_instrument_types.py` enforce the approved rules and examples.
