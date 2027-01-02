from typing import cast

import pytest

from instrum.seeds import SEED_DERIVATION, derive_seed


def test_seed_derivation_is_versioned_and_stable():
    assert SEED_DERIVATION == "sha256-v1"
    assert derive_seed(42, "split") == 2481913997
    assert derive_seed(42, "split") == derive_seed(42, "split")
    assert derive_seed(42, "model:logistic_regression") == 4183843168


def test_seed_derivation_varies_by_base_seed_and_purpose():
    assert derive_seed(42, "split") != derive_seed(42, "cv")
    assert derive_seed(42, "split") != derive_seed(43, "split")
    assert derive_seed(42, "trial:0") != derive_seed(42, "trial:1")
    for seed in (derive_seed(42, "split"), derive_seed(42, "cv")):
        assert 0 <= seed < 2**32


def test_seed_derivation_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        derive_seed(-1, "split")
    with pytest.raises(TypeError):
        derive_seed(True, "split")
    with pytest.raises(ValueError):
        derive_seed(42, "  ")
    with pytest.raises(TypeError):
        derive_seed(42, cast(str, 7))
