# Configuration and tracking

`configs/mvp.yaml` is the versioned foundation configuration for MVP runs.
`load_config` in `src/instrum/config.py` validates it and resolves local paths.

## Schema

`schema_version: "1"` contains three sections:

- `seeds.base_seed`: non-negative integer base seed for all stochastic work.
- `seeds.derivation`: versioned seed-derivation convention, currently
  `sha256-v1`.
- `artifacts`: local artifact root and paths relative to that root:
  - `annotations`: versioned programmatic clip annotations
    (`annotations.parquet`).
  - `splits`: deterministic split and cross-validation assignments.
  - `runs`: saved per-run configurations, seeds, metrics, plots, and
    references to artifacts.
  - `models`: saved trained models.
  - `reports`: generated evaluation and analysis reports.
- `mlflow`: `tracking_uri`, `experiment_name`, and `artifact_location` for
  later experiment runs. The default experiment name is `instrum-mvp`.

Relative paths in the YAML resolve from the repository root, not the current
working directory. Relative local MLflow locations are normalized to absolute
`file://` URIs on load; remote tracking URIs are preserved as written.

## Environment overrides

Environment variables override the versioned configuration for machine-local
locations:

| Variable | Overrides |
| --- | --- |
| `INSTRUM_ARTIFACT_ROOT` | `artifacts.root` and therefore every relative artifact path |
| `INSTRUM_MLFLOW_TRACKING_URI` | `mlflow.tracking_uri` |
| `MLFLOW_TRACKING_URI` | `mlflow.tracking_uri` when the `INSTRUM_` variable is unset |
| `INSTRUM_MLFLOW_EXPERIMENT_NAME` | `mlflow.experiment_name` |
| `MLFLOW_EXPERIMENT_NAME` | `mlflow.experiment_name` when the `INSTRUM_` variable is unset |
| `INSTRUM_MLFLOW_ARTIFACT_LOCATION` | `mlflow.artifact_location` |

```python
from instrum.config import load_config

config = load_config()
config.artifacts.annotations
config.mlflow.tracking_uri
config.mlflow.experiment_name
```

The MLflow runner will use these resolved settings when it creates and reloads
runs, so experiments keep the configured tracking store and local artifact
locations without changing code. Generated local artifacts (`artifacts/`,
`mlruns/`, and `mlflow.db*`) are ignored by Git; curated versioned data belongs
under `data/`.

Focused tests in `tests/test_config.py` cover the committed configuration,
path resolution, overrides, and validation errors.
