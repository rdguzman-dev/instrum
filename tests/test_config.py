from pathlib import Path

import pytest
import yaml

from instrum.config import (
    DEFAULT_CONFIG_PATH,
    REPO_ROOT,
    SCHEMA_VERSION,
    load_config,
)
from instrum.seeds import SEED_DERIVATION


def _config_payload(
    *,
    schema_version: object = SCHEMA_VERSION,
    base_seed: object = 7,
    derivation: object = SEED_DERIVATION,
    artifact_root: object = "local-artifacts",
    tracking_uri: object = "file:tracking",
) -> dict[str, object]:
    return {
        "schema_version": schema_version,
        "seeds": {
            "base_seed": base_seed,
            "derivation": derivation,
        },
        "artifacts": {
            "root": artifact_root,
            "annotations": "annotations.parquet",
            "splits": "splits",
            "runs": "runs",
            "models": "models",
            "reports": "reports",
        },
        "mlflow": {
            "tracking_uri": tracking_uri,
            "experiment_name": "instrum-test",
            "artifact_location": "tracking-artifacts",
        },
    }


def _write_config(path: Path, payload: dict[str, object]) -> Path:
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return path


def test_committed_config_declares_versioned_foundations():
    config = load_config(environ={})

    assert DEFAULT_CONFIG_PATH == REPO_ROOT / "configs" / "mvp.yaml"
    assert config.schema_version == SCHEMA_VERSION == "1"
    assert config.seeds.base_seed == 42
    assert config.seeds.derivation == SEED_DERIVATION == "sha256-v1"

    artifact_root = (REPO_ROOT / "artifacts").resolve()
    assert config.artifacts.root == artifact_root
    assert config.artifacts.annotations == artifact_root / "annotations.parquet"
    assert config.artifacts.splits == artifact_root / "splits"
    assert config.artifacts.runs == artifact_root / "runs"
    assert config.artifacts.models == artifact_root / "models"
    assert config.artifacts.reports == artifact_root / "reports"

    assert config.mlflow.experiment_name == "instrum-mvp"
    assert config.mlflow.tracking_uri == (
        (REPO_ROOT / "mlruns").resolve().as_uri()
    )
    assert config.mlflow.artifact_location == (
        (REPO_ROOT / "mlruns" / "artifacts").resolve().as_uri()
    )


def test_environment_overrides_artifact_and_mlflow_locations(tmp_path):
    artifact_root = tmp_path / "machine-artifacts"
    tracking_store = tmp_path / "tracking"
    mlflow_artifacts = tmp_path / "mlflow-artifacts"

    config = load_config(
        environ={
            "INSTRUM_ARTIFACT_ROOT": str(artifact_root),
            "MLFLOW_TRACKING_URI": str(tracking_store),
            "MLFLOW_EXPERIMENT_NAME": "override-experiment",
            "INSTRUM_MLFLOW_ARTIFACT_LOCATION": str(mlflow_artifacts),
        }
    )

    resolved_root = artifact_root.resolve()
    assert config.artifacts.root == resolved_root
    assert config.artifacts.annotations == resolved_root / "annotations.parquet"
    assert config.artifacts.splits == resolved_root / "splits"
    assert config.artifacts.runs == resolved_root / "runs"
    assert config.artifacts.models == resolved_root / "models"
    assert config.artifacts.reports == resolved_root / "reports"
    assert config.mlflow.tracking_uri == tracking_store.resolve().as_uri()
    assert config.mlflow.experiment_name == "override-experiment"
    assert config.mlflow.artifact_location == (
        mlflow_artifacts.resolve().as_uri()
    )


def test_instrum_environment_variables_take_precedence_over_mlflow_ones():
    config = load_config(
        environ={
            "INSTRUM_MLFLOW_TRACKING_URI": "http://localhost:5000",
            "MLFLOW_TRACKING_URI": "http://localhost:6000",
            "INSTRUM_MLFLOW_EXPERIMENT_NAME": "instrum-override",
            "MLFLOW_EXPERIMENT_NAME": "mlflow-override",
        }
    )

    assert config.mlflow.tracking_uri == "http://localhost:5000"
    assert config.mlflow.experiment_name == "instrum-override"


def test_relative_paths_resolve_from_base_dir(tmp_path):
    config_path = _write_config(
        tmp_path / "custom.yaml", _config_payload(base_seed=11)
    )

    config = load_config(config_path, environ={}, base_dir=tmp_path)

    assert config.seeds.base_seed == 11
    assert config.artifacts.root == (tmp_path / "local-artifacts").resolve()
    assert config.artifacts.models == (
        (tmp_path / "local-artifacts").resolve() / "models"
    )
    assert config.mlflow.tracking_uri == (
        (tmp_path / "tracking").resolve().as_uri()
    )
    assert config.mlflow.artifact_location == (
        (tmp_path / "tracking-artifacts").resolve().as_uri()
    )


def test_config_validation_rejects_unsupported_or_malformed_values(tmp_path):
    unsupported = _write_config(
        tmp_path / "unsupported.yaml",
        _config_payload(schema_version="2"),
    )
    with pytest.raises(ValueError, match="unsupported config schema_version"):
        load_config(unsupported, environ={})

    negative_seed = _write_config(
        tmp_path / "negative-seed.yaml",
        _config_payload(base_seed=-1),
    )
    with pytest.raises(ValueError, match="non-negative"):
        load_config(negative_seed, environ={})

    bad_derivation = _write_config(
        tmp_path / "bad-derivation.yaml",
        _config_payload(derivation="md5-v1"),
    )
    with pytest.raises(ValueError, match="unsupported seed derivation"):
        load_config(bad_derivation, environ={})

    payload = _config_payload()
    del payload["mlflow"]
    missing = _write_config(tmp_path / "missing.yaml", payload)
    with pytest.raises(ValueError, match="missing keys"):
        load_config(missing, environ={})

    payload = _config_payload()
    payload["unexpected"] = True
    extra = _write_config(tmp_path / "extra.yaml", payload)
    with pytest.raises(ValueError, match="unknown keys"):
        load_config(extra, environ={})
