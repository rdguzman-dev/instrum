# Reproducibility

## Random seeds

All stochastic work derives named seeds from the single versioned
`seeds.base_seed` in `configs/mvp.yaml` using the `sha256-v1` convention in
`src/instrum/seeds.py`. Do not use unseeded process-global randomness or
Python's built-in `hash` for seed derivation.

```python
from instrum.config import load_config
from instrum.seeds import derive_seed

config = load_config()
split_seed = derive_seed(config.seeds.base_seed, "split")
model_seed = derive_seed(config.seeds.base_seed, "model:logistic_regression")
```

`derive_seed` returns a stable unsigned 32-bit integer for a base seed and
purpose string. The same inputs always produce the same seed across processes,
machines, and Python hash-randomization states, while different purposes get
independent seeds. Use fixed, descriptive purpose identifiers such as
`split`, `cv`, `model:<name>`, `trial:<n>`, and
`permutation_importance`. Changing a purpose string changes its derived seed.

Record the base seed with every run configuration. Do not mutate the
committed base seed for an ad hoc run; supply an explicit override in the run
configuration so the run remains reproducible.

Focused tests in `tests/test_seeds.py` pin the derivation algorithm and check
determinism, distinctness, and input validation.
