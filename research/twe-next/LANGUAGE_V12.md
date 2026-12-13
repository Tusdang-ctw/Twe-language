# Twe Next v1.2 experimental syntax

The recommended extended block frontend is a backwards-compatible source-to-source lowering to typed IR. Use extended2.convert before twe_extended2.compile_source. The original compiler and runtime remain in this directory unchanged.

## New syntax
```twn
game "Gallery"
world 2d [16, 12]
var active = false
var visits = 0
actor walker
  at: [-4, 0]
  move: "player"
  speed: 5
actor tile
  at: [0, 0]
  on enter
    set visits = visits + 1
    hud "Visits {visits}"
on press E
  when !active
  set active = true
  else
  set active = false
```
- Actor-scoped on enter targets the unique explicitly declared player; ambiguity is an error. on touch NAME inside an actor targets contact between NAME and that actor.
- HUD action appends a unique validated template (max 12); reset restores initial templates. HUD shorthand at top level: hud visits active.
- An else branch executes when the rule guard is false, with the guard evaluated only once for that rule invocation. No arbitrary nested if/else implementation; existing normalization of separate guards creates separate independent rules. Do not assume full Python semantics.
- Key aliases include letters, digit keys, Space, Enter, arrow key codes. Browser key R retains reset behavior.
- Compatible operators !, &&, || are normalized outside strings; True/False normalize to true/false.
- Contiguous declarations of the same actor with identical properties and positive uniform horizontal spacing can be merged to a grid; conflicting declarations remain invalid.
- spawn NAME at [x,z] + [dx,dz] * scalar lowers into two scalar expressions.
- State and actor names use separate namespaces. Each namespace still rejects duplicate declarations unless actor grouping applies.
- A bare unguarded event with no actions is a no-op.
- The strict compiler still rejects unknown actor fields, undeclared variables, invalid types, unsupported expressions and invalid actions. No hidden benchmark requirements are used in lowering.

## Development protocol
Original TweBench-v1 and TweBench-v1.1 are preserved. Original benchmark tasks and tests unchanged; strict movement audit also used. Every experiment uses the same installed Qwen2.5-Coder 1.5B Q4_K_M model, no training. These are repeated single-seed development-suite tests, not fresh held-out generalization.

## Run
```powershell
py -3.12 -m unittest discover -s tests -v
py -3.12 bench/extended2_compact.py --self-test
py -3.12 bench/extended2_compact.py --model qwen2.5-coder:1.5b --suite all --seeds 42 --rounds 2 --out results/new-run
```
Use a new output directory. The other experimental frontends (familiar.py, flat.py, typed.py) are preserved for research but not recommended based on their measured scores.
