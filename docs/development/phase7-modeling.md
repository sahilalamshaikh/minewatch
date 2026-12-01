# MineWatch Phase 7 — Comparative Model Development

## Status

Supervised model training is **not enabled**. The repository contains no Phase 6 raster outputs and no independently verified reference observations. It would be scientifically misleading to assign sample counts or accuracy figures in this state.

The implementation provides:

- A reference-observation schema and loader.
- Definite-vs-uncertain class handling.
- Spatially disjoint GroupKFold partition helpers.
- Logistic regression, Random Forest and Gradient Boosting baselines.
- Precision, recall, F1, binary IoU and confusion-matrix calculations.
- Model configuration and serialization helpers.
- An API status endpoint for honest model-readiness reporting.
- A CLI entry point that refuses to synthesize a training run.

## Reference classes

The loader accepts only these definitive or uncertain classes:

1. `mining_disturbance`
2. `non_mining_disturbance`
3. `stable`
4. `uncertain`

Uncertain observations are excluded unless a future explicitly uncertainty-aware implementation is approved. Each reference observation must include source, date, confidence, reviewer and evidence. The loader requires a CRS and rejects invalid or empty geometry.

## Feature sets

- Sentinel-2: NDVI, BSI, NDVI/BSI temporal change, B02, B04, B08, B11 and B12.
- Sentinel-1: VV, VH, VV/VH ratio and temporal VV/VH change.
- Combined: aligned optical/radar features plus a quality indicator.

Feature availability is not assumed; missing data must remain excluded or carry an explicit quality/missingness indicator.

## Validation design

Use spatial groups representing disjoint mine sectors or sites. Group membership must precede feature selection and model fitting. The test partition must not be used for threshold or hyperparameter tuning.

The implementation currently enforces:

- at least two spatial groups;
- equal feature, label and group lengths;
- finite feature values;
- at least two reference classes;
- no random pixel partition for leakage-sensitive evaluation.

Year-wise evaluation can be added once every experiment has a common temporal denominator and enough spatially disjoint reference observations.

## Supervised execution blockers

The [Phase 7 entry point](../../scripts/run_phase7_models.py) searches for:

- an approved mine-AOI file;
- real raster feature outputs;
- independently verified reference observations;
- a model configuration.

It returns an explicit blocked report and `metrics: null`. It has not generated synthetic labels or model artifacts.

The API reports the same state at `GET /api/v1/diagnostics/models`.

## Experimental design

When prerequisites are available, all three experiments will use:

- identical reference observations;
- identical spatial train/test groups;
- identical temporal periods;
- identical positive-class definitions;
- fixed random seed 42;
- separate, model-artifact and feature-config files.

Models will begin with interpretable logistic regression, Random Forest and optionally Gradient Boosting baselines. Complex architectures require a larger independent reference dataset and are not implemented here.

## Metrics

The implementation provides binary metrics against a defined positive class:

- precision;
- recall;
- F1;
- IoU;
- confusion matrix;
- sample count.

Class-wise and area-based metrics require enough reference geometry and evaluation design. No accuracy comparison is currently reported.

## Test status

The Phase 7 unit suite covers:

- feature-matrix validation;
- NaN/Infinity rejection;
- spatial partition disjointness;
- supported baselines;
- binary metric calculations;
- uncertain-sample exclusion;
- model diagnostics status.

Real-data model integration tests remain intentionally absent until actual rasters and independent labels exist.
