"""Load the versioned project configuration for reproducible MVP runs."""

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from instrum.seeds import SEED_DERIVATION

SCHEMA_VERSION = "1"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPO_ROOT / "configs" / "mvp.yaml"

_SEED_KEYS = frozenset({"base_seed", "derivation"})
_ARTIFACT_KEYS = frozenset(
    {"root", "annotations", "splits", "runs", "models", "reports"}
)
_MLFLOW_KEYS = frozenset(
    {"tracking_uri", "experiment_name", "artifact_location"}
)
_TOP_LEVEL_KEYS = frozenset(
    {"schema_version", "seeds", "artifacts", "mlflow"}
)


@dataclass(frozen=True)
class SeedConfig:
    """Base seed and derivation convention for all stochastic work."""

    base_seed: int
    derivation: str


@dataclass(frozen=True)
class ArtifactConfig:
    """Resolved local locations for generated project artifacts."""

    root: Path
    annotations: Path
    splits: Path
    runs: Path
    models: Path
    reports: Path


@dataclass(frozen=True)
class MLflowConfig:
    """MLflow tracking settings for later experiment runs."""

    tracking_uri: str
    experiment_name: str
    artifact_location: str


@dataclass(frozen=True)
class ProjectConfig:
    """Complete versioned configuration foundation."""

    schema_version: str
    seeds: SeedConfig
    artifacts: ArtifactConfig
    mlflow: MLflowConfig


def load_config(
    path: Path = DEFAULT_CONFIG_PATH,
    environ: Mapping[str, str] | None = None,
    base_dir: Path | None = None,
) -> ProjectConfig:
    """Load and validate the versioned project configuration.

    Relative artifact paths and local MLflow locations resolve from `base_dir`,
    which defaults to the repository root. Environment overrides are documented
    in `docs/configuration.md`.
    """
    env = os.environ if environ is None else environ
    root_dir = REPO_ROOT if base_dir is None else base_dir
    data = _require_mapping(
        yaml.safe_load(path.read_text(encoding="utf-8")),
        str(path),
    )
    _check_keys(data, _TOP_LEVEL_KEYS, str(path))
    schema_version = data["schema_version"]
    if schema_version != SCHEMA_VERSION:
        raise ValueError(
            f"unsupported config schema_version: {schema_version!r}"
        )
    return ProjectConfig(
        schema_version=SCHEMA_VERSION,
        seeds=_load_seeds(data["seeds"]),
        artifacts=_load_artifacts(data["artifacts"], env, root_dir),
        mlflow=_load_mlflow(data["mlflow"], env, root_dir),
    )


def _load_seeds(value: object) -> SeedConfig:
    data = _require_mapping(value, "seeds")
    _check_keys(data, _SEED_KEYS, "seeds")
    base_seed = data["base_seed"]
    if isinstance(base_seed, bool) or not isinstance(base_seed, int):
        raise TypeError("seeds.base_seed must be an integer")
    if base_seed < 0:
        raise ValueError("seeds.base_seed must be non-negative")
    derivation = _require_str(data["derivation"], "seeds.derivation")
    if derivation != SEED_DERIVATION:
        raise ValueError(f"unsupported seed derivation: {derivation!r}")
    return SeedConfig(base_seed=base_seed, derivation=derivation)


def _load_artifacts(
    value: object, env: Mapping[str, str], root_dir: Path
) -> ArtifactConfig:
    data = _require_mapping(value, "artifacts")
    _check_keys(data, _ARTIFACT_KEYS, "artifacts")
    root_value = env.get("INSTRUM_ARTIFACT_ROOT") or _require_str(
        data["root"], "artifacts.root"
    )
    root = _resolve_path(_require_str(root_value, "artifacts.root"), root_dir)
    return ArtifactConfig(
        root=root,
        annotations=_artifact_path(
            root, data["annotations"], "artifacts.annotations"
        ),
        splits=_artifact_path(root, data["splits"], "artifacts.splits"),
        runs=_artifact_path(root, data["runs"], "artifacts.runs"),
        models=_artifact_path(root, data["models"], "artifacts.models"),
        reports=_artifact_path(root, data["reports"], "artifacts.reports"),
    )


def _load_mlflow(
    value: object, env: Mapping[str, str], root_dir: Path
) -> MLflowConfig:
    data = _require_mapping(value, "mlflow")
    _check_keys(data, _MLFLOW_KEYS, "mlflow")
    tracking_uri = _resolve_mlflow_location(
        _env_or_config(
            env,
            ("INSTRUM_MLFLOW_TRACKING_URI", "MLFLOW_TRACKING_URI"),
            data["tracking_uri"],
            "mlflow.tracking_uri",
        ),
        root_dir,
    )
    experiment_name = _env_or_config(
        env,
        ("INSTRUM_MLFLOW_EXPERIMENT_NAME", "MLFLOW_EXPERIMENT_NAME"),
        data["experiment_name"],
        "mlflow.experiment_name",
    )
    artifact_location = _resolve_mlflow_location(
        _env_or_config(
            env,
            ("INSTRUM_MLFLOW_ARTIFACT_LOCATION",),
            data["artifact_location"],
            "mlflow.artifact_location",
        ),
        root_dir,
    )
    return MLflowConfig(
        tracking_uri=tracking_uri,
        experiment_name=experiment_name,
        artifact_location=artifact_location,
    )


def _require_mapping(value: object, context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TypeError(f"expected mapping for {context}")
    mapping: dict[str, Any] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise TypeError(f"expected string keys in {context}")
        mapping[key] = item
    return mapping


def _check_keys(
    data: Mapping[str, Any], expected: frozenset[str], context: str
) -> None:
    missing = sorted(expected - data.keys())
    extra = sorted(data.keys() - expected)
    if missing:
        raise ValueError(f"missing keys in {context}: {', '.join(missing)}")
    if extra:
        raise ValueError(f"unknown keys in {context}: {', '.join(extra)}")


def _require_str(value: object, context: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{context} must be a string")
    if not value.strip():
        raise ValueError(f"{context} must be non-empty")
    return value


def _resolve_path(value: str, base_dir: Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = base_dir / path
    return path.resolve()


def _artifact_path(root: Path, value: object, context: str) -> Path:
    path = Path(_require_str(value, context))
    if path.is_absolute():
        return path
    return root / path


def _env_or_config(
    env: Mapping[str, str],
    names: Sequence[str],
    config_value: object,
    context: str,
) -> str:
    for name in names:
        value = env.get(name)
        if value:
            return value
    return _require_str(config_value, context)


def _resolve_mlflow_location(value: str, base_dir: Path) -> str:
    if value.startswith("file:"):
        remainder = value[len("file:") :]
        if remainder.startswith("//"):
            return value
        return _resolve_path(remainder, base_dir).as_uri()
    if "://" in value:
        return value
    return _resolve_path(value, base_dir).as_uri()
