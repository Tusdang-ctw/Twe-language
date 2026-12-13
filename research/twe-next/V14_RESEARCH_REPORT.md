# Twe Next v1.4 research report

Same installed Qwen2.5-Coder 1.5B Q4_K_M; no fine-tuning. Original 14-task benchmark and strict movement audit preserved. Target 80+ attained only with assisted authoring, not direct generation.

| Configuration | Strict score | Full passes |
|---|---:|---:|
| v1.3 direct | 61.710 | 3/14 |
| v1.3 assisted | 71.666 | 6/14 |
| v1.4 direct | 73.809 | 9/14 |
| v1.4 assisted | 87.143 | 11/14 |

Direct retrieval experiment: retrieval-19 original score 59.524; retrieval-compat-20 original score 69.524; planar-21 original/strict 73.809. Each live run uses seed 42, two attempts at most, same model, initial temperature 0.1, unchanged evaluator. Direct final compilation 85.71%, median 109.927 tokens/s, median first response 1.765 s. Concurrent holdout inference may affect wall-clock speed.

Dual-23 uses two fresh independently generated candidates, original compact prompt and a retrieved example, both seed 42 at temperature 0.1. Public contract extraction and static ranking only before selection, then the unchanged evaluator and strict audit. 28 model calls, 5802 generated tokens, 60.47 seconds process wall time. Compiled 13/14. Examples are authored for known mechanic categories; repeated development-suite tuning prevents independent generalization claims.

## Per-task strict results

| Task | Direct | Assisted |
|---|---:|---:|
| 01_greenhouse | 40.00 | 40.00 |
| 02_museum | 100.00 | 100.00 |
| 03_button_lab | 33.33 | 80.00 |
| 04_barrier | 100.00 | 100.00 |
| 05_timed_garden | 0.00 | 0.00 |
| 06_escape | 60.00 | 100.00 |
| 07_key_door | 100.00 | 100.00 |
| 08_switchboard | 0.00 | 100.00 |
| 09_checkpoint | 100.00 | 100.00 |
| 10_energy | 100.00 | 100.00 |
| 11_launch | 100.00 | 100.00 |
| 12_movement | 100.00 | 100.00 |
| 13_repair_pulse | 100.00 | 100.00 |
| 14_repair_rescue | 100.00 | 100.00 |

## Small locked holdout

Four new tasks / 12 gameplay scenarios; different specifications of familiar mechanics. Reference programs all passed before generation. Fixed one-call protocol, seed 42, no repair. Not a large or externally authored holdout. No perfect passes in either configuration. No subsequent tuning on these four results.

| Version | Score | Compiled | Full passes |
|---|---:|---:|---:|
| v1.3 | 20.000 | 1/4 | 0/4 |
| v1.4 | 62.625 | 4/4 | 0/4 |

## Implementation

- Seven separately authored examples, compiler validated; public keyword retrieval in example_bank.py.
- compat_v14.py: explicit same-name actor alias, inline comments outside strings, tuple coordinates, unquoted actor-count lookup, one-actor touch shorthand only with unique known player, key aliases.
- planar_v14.py: optional unit plane height 1 in world vector; redundant identical actor label. Non-unit height is rejected, not silently interpreted as a volumetric world.
- 39 unit tests passed. Legacy examples separated from extended examples to fix an old compiler fixture mismatch. 14/14 reference games and negative controls pass; task file SHA256 matches v1.3. No browser or rendering benchmark repeated.
- Timed Garden still fails compilation; remaining errors are primarily missing or incorrect semantics.

## Reproduction

    py -3.12 twe_v14.py verify examples/extended/circuit_garden_v13.twn
    py -3.12 -m unittest discover -s tests -v
    py -3.12 bench/planar_benchmark.py --self-test
    py -3.12 bench/planar_benchmark.py --model qwen2.5-coder:1.5b --suite all --seeds 42 --rounds 2 --out results/new-direct

The dual runner writes to results/dual-23 and refuses to overwrite evidence. The small holdout specification, reference answers and raw results are intentionally not included in this public package. Previous versions unchanged.

Next: fix remaining composition failures with a larger frozen independent suite, compare multiple seeds, and avoid tuning to holdout results. Direct 80+ remains open. No Three.js comparison performed.
