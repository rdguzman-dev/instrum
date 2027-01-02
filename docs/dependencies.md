# Dependencies

- Do not add a dependency without first explaining why it is necessary.
- Prefer the project's existing dependencies and standard library where
  practical, but do not reinvent the wheel when a new external dependency would
  cleanly solve the given problem.

## Inventory

- `pyyaml` parses the upstream MedleyDB metadata YAML files when building the
  versioned source inventory.

## Configuration and reproducibility foundations

- `pyyaml` also parses the versioned `configs/mvp.yaml`, so the configuration
  foundation adds no new runtime dependency.
- Seed derivation uses the standard-library `hashlib` module; no
  random-number package is needed to define stable per-purpose seeds.
- MLflow tracking settings and local artifact locations are configured now,
  but `mlflow` is not installed yet. The experiment runner will add it when
  it first creates and reloads tracked runs, keeping this foundation free of
  unused dependencies.
