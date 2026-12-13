# Twe Next v1.4 (research prototype)

This isolated experiment explores compact game-authoring syntax for small language models. It is NOT the Rust Twe compiler, not a drop-in replacement, and not a production release. The upstream compiler, APIs, file format and wgpu renderer are unchanged. The experimental .twn format compiles to JSON IR interpreted by a separate JavaScript runtime. The 3D view uses planar gameplay, not general 3D physics. No rendering superiority over Three.js has been established.

## Quick start

Python 3.12 and Node.js 20+ (tested on Node 24). No third-party packages for compiler or headless tests. From this directory:

    python -m unittest discover -s tests -v
    python bench/planar_benchmark.py --self-test
    python twe_v14.py verify examples/extended/circuit_garden_v13.twn
    python twe_v14.py build examples/extended/circuit_garden_v13.twn --out build/circuit

Open build/circuit/index.html in a browser. WASD/arrows move, E toggles the switch, R resets. Experimental implicit-state initialization requires --infer-state in the CLI. LANGUAGE.md describes canonical syntax; LANGUAGE_V12.md and the compiler/tests describe extensions.

## Benchmark

With an existing local Ollama server and installed qwen2.5-coder:1.5b:

    python bench/planar_benchmark.py --model qwen2.5-coder:1.5b --suite all --seeds 42 --rounds 2 --out results/direct
    python bench/dual_v14.py

The latter uses two candidates, public-only declaration reconciliation and selection before private evaluator checks. It refuses to overwrite its fixed output directory. Use a trusted test environment; this prototype is not a security sandbox. Model inference uses only localhost; no models are downloaded automatically.

Historical single-seed strict development scores: 73.81 direct (9/14 fully passed) and 87.14 assisted (11/14). Neither is an independent estimate of broad capability. The development benchmark is included for reproducibility; do not train on it. A separate four-task holdout scored 62.63 with no full passes; its contents are not published here. No fine-tuning was performed. See V14_RESEARCH_REPORT.md for methods and limits. These results do not apply to upstream .twe or its benchmark.

## Scope

Typed state, actor roles, repeatable placement, scoped contact, fixed-step events, nested if/else and compatibility aliases. Public-spec extraction is heuristic and can misinterpret requirements. Native Twe integration requires a separately designed lowering/port, Rust compiler tests and compatibility checks before any default syntax changes.
