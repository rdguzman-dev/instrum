"""Derive deterministic random seeds from the versioned base seed."""

import hashlib

SEED_DERIVATION = "sha256-v1"
_SEED_NAMESPACE = "instrum"


def derive_seed(base_seed: int, purpose: str) -> int:
    """Derive a stable 32-bit seed for one named stochastic purpose.

    Purposes are explicit identifiers such as `"split"`, `"cv"`,
    `"model:logistic_regression"`, or `"trial:0"`. The mapping from base seed
    and purpose to derived seed is versioned by `SEED_DERIVATION` and does not
    depend on Python's per-process hash randomization.
    """
    if isinstance(base_seed, bool) or not isinstance(base_seed, int):
        raise TypeError("base_seed must be an integer")
    if base_seed < 0:
        raise ValueError("base_seed must be non-negative")
    if not isinstance(purpose, str):
        raise TypeError("purpose must be a string")
    if not purpose.strip():
        raise ValueError("purpose must be a non-empty string")
    material = (
        f"{_SEED_NAMESPACE}:{SEED_DERIVATION}:{base_seed}:{purpose}"
    ).encode()
    digest = hashlib.sha256(material).digest()
    return int.from_bytes(digest[:4], "big")
