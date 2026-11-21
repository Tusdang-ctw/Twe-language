---
name: twe-core
description: >
  Writes, edits and debugs Twe game code (.twe files): scenes and states, entities, input,
  2D drawing and HUDs, and the twec verify then run loop. Use when a project has .twe files or
  a twe.toml, the user mentions Twe or twec, or a .twe program fails to parse, verify or run
  ("name is not defined", "operator + is not defined", a game that does nothing). Not for 3D
  looks, materials, lights and cameras (twe-3d) or building and publishing a game (twe-ship).
---

# Twe core

Twe is a game-first scripting language: `scene`, `state`, `entity`, `visual`, `particles` and
`dialogue` are keywords, and `twec` runs, checks, formats and builds `.twe` files. It looks like
Python and is not Python. Habits from Python, Lua, GDScript and JavaScript are the main source of
broken Twe, so check names and rules here instead of guessing. Targets twec 0.1 (web3d line,
2026-11).

## When to use

- Writing a new `.twe` game or feature, or editing one: movement, enemies, waves, scoring,
  menus, a HUD, save data, sound.
- A `.twe` file fails `twec verify`, `twec run` or `twec play`, or runs but misbehaves.
- Not this skill: `look:` blocks, `visual` surface materials, lights, post-effects and the 3D
  camera (`twe-3d`); `twec build`, web builds, assets and publishing (`twe-ship`).

## Workflow

1. **Find the toolchain.** `twec version` prints `twec 0.1.0`. In a checkout of the Twe repo
   with no `twec` on the PATH, use `cargo run --release --` in place of `twec`.
2. **Read one working example** close to the task before writing: a `.twe` file in the project,
   or the snake program in [`references/primer.md`](references/primer.md).
3. **Confirm every builtin you call.** `twec stdlib --category random` lists a namespace with
   its parameter names; `twec stdlib --json` lists all of them. A name not in that list does
   not exist. Inventing builtins is the most common error.
4. **Write the code** with the rules below.
5. **Run `twec verify file.twe`** and repeat until the report has no errors. It prints one JSON
   object; each diagnostic has `kind`, `line`, `col`, `message`, `help`, and sometimes
   `fix.edits` (`{line, col, len, replace}`) you can apply as is. Read the warnings too: a
   `condition-always-true` warning is a bug.
6. **Run it headless.** `twec run --frames 120 file.twe` runs 120 ticks (2 s) and shows
   `print` output and runtime errors. For a picture, `TWE_CAPTURE=60:shot.png twec play
   file.twe` saves frame 60 of a 2D game at 640 × 480 and exits; open the PNG and look at it.
7. **Ask the user to play it** with `twec play file.twe` (2D) or `twec play3d file.twe` (3D)
   and report what they see, because input and game feel can't be checked headless.

A pass is a `verify` report with `"errors":0`, a `run` with no `runtime error` line, and a
capture that shows what the task asked for.

## Rules that differ from other languages

- **Only `false` is false.** `0`, `""`, `nil` and `[]` are all true. Write `if n != 0:`,
  `if xs.length > 0:`, `if target != nil:`.
- **No implicit string conversion.** `"hp: " + hp` is an error; interpolate: `"hp: {hp}"`.
- **`let` is constant, `var` is mutable**, and `x = 1` only updates a name that already exists.
  State shared between handlers is a top-level `var`. Re-declaring a visible name is an error.
- **Integer division truncates**: `7 / 2` is `3`. Write `7.0 / 2` for `3.5`.
- **No `%` operator**: `math.mod(a, b)`. `50%` is a percent literal.
- **Ranges, not `range()`**: `for i in 0..<n:` (end excluded), `0..n` (end included).
- **Lists**: `.length` is a field; the methods are `.append`, `.prepend`, `.pop_back`,
  `.pop_front`, `.contains`, `.set(i, x)`; `x in xs` tests membership. Nothing else.
- **Keyword arguments** use `name: value` and come after every positional argument.
- **Drawing (`rect`, `circle`, `text`, `sprite`, ...) only inside `on render():`.** Change state in
  `on update(dt):`, a state's handlers, or `every`.
- **`return` only in a `function` or a method.** In a handler, wrap the rest in an `if`.
- **One top-level `on update(dt):` and one `on render():`**; a second replaces the first.
- **Key events (`on key_press.space:`) and `every 1s:` live inside a `state`.** Elsewhere, test
  input each tick: `if key_press.space:`.
- **`-> name` switches state** and is only valid inside a `state` block.
- **`wait 0.5s` only pauses a state's entry body** (statements directly under `state x:`, or
  its `on enter:`). In `on update`, count a timer down instead.
- **4-space indentation**, never tabs mixed with spaces.

## Patterns

### A scene with states, input, a timer and a HUD

```twe
var best = 0

scene Game:
    var x = 320.0
    var score = 0
    var left = 30.0
    initial: playing

    state playing:
        on update(dt):
            if key.left or key.a:
                x -= 240.0 * dt
            if key.right or key.d:
                x += 240.0 * dt
            x = math.clamp(x, 16.0, 624.0)
            left -= dt
            if left <= 0.0:
                best = math.max(best, score)
                -> over
        every 1s:
            score += 1
        on render():
            rect(at: (x - 16, 440), size: (32, 16), color: color.cyan)
            text("Score {score}   {math.floor(left)} s", at: (10, 24), size: 20, color: color.white)

    state over:
        on render():
            text("Time! Score {score}, best {best}. R to retry", at: (120, 240), size: 20, color: color.yellow)
        on key_press.r:
            score = 0
            left = 30.0
            -> playing
```

### Entities: spawn, update, query, despawn

```twe
entity Coin:
    var pos = (0, 0)
    var spin = 0.0
    function update(dt):
        spin += dt

var player = (320.0, 240.0)
var collected = 0

for i in 0..<5:
    spawn Coin at (random.int(20..<620), random.int(20..<460))

on update(dt):
    player = player + (mouse.x - player.x, mouse.y - player.y) * math.min(1.0, dt * 8.0)
    for c in entities.of(Coin):
        let d = c.pos - player
        if d.x * d.x + d.y * d.y < 400:
            collected += 1
            despawn c

on render():
    for c in entities.of(Coin):
        circle(at: c.pos, radius: 6, color: color.yellow)
    circle(at: player, radius: 10, color: color.cyan)
    text("Coins {collected} / {collected + entities.count(Coin)}", at: (10, 24), size: 18, color: color.white)
```

`spawn` sets `pos` from `at`; `let c = spawn Coin at p` also gives back the new entity to set
other fields on. Inside a method, fields are read by bare name or `self.name`. An entity's
`update(dt)` runs every tick after the top-level `on update`.

## Gotchas

Most of these are reported by `twec verify`; the kind it reports is in brackets.

| Symptom | Cause | Fix |
|---|---|---|
| `if count:` / `if xs:` / `if target:` always runs [`condition-always-true`] | only `false` is false | compare: `count != 0`, `xs.length > 0`, `target != nil` |
| `if not xs:` never runs [`condition-always-false`] | `not` of a non-bool is `false` | `xs.length == 0` |
| `operator '+' is not defined on string and int` [`type-error.string-join`] | no implicit conversion | `"hp: {hp}"` |
| `random.int takes 1 argument, got 2` [`call-error.arguments`] | it takes a range | `random.int(0..<10)` |
| `Twe has no % operator` | modulo is a function | `math.mod(a, b)` |
| `Twe strings have no f prefix` | f-strings are Python | every string interpolates: `"x = {x}"` |
| `name 'len'` / `'range'` / `'True'` / `'None'` is not defined | other languages' names | `xs.length`, `0..<n`, `true`, `nil` (verify's `fix` swaps the last two) |
| `list has no field 'len'` / `'sort'` | lists have six methods | `.length`; sort by hand or keep data ordered |
| `assignment to undeclared name` | `x = 1` doesn't declare | `var x = 1` first, at the top level if shared |
| `name 'x' is not visible here` | a local of another handler | make it a top-level `var` or pass it in |
| `rect() must be called from inside on render()` | drawing in update | move drawing to `on render():` |
| `` `on key_press.space:` only works inside a state `` | handler at top level | put it in a `state`, or `if key_press.space:` in `on update` |
| `` `return` `` reported in a handler [`scope-error.return`] | only functions return | wrap the rest in `if`, or move the body into a function |
| first `on update` never runs [`duplicate-handler`] | the second replaced it | merge into one handler |
| `` `wait` can't pause this handler `` [`scope-error.wait`] | only a state's entry body pauses | count a timer down, or `every 0.5s:` in a state |
| `positional argument cannot follow keyword arguments` | order | positional first, then `name: value` |
| `7 / 2` gives `3` | integer division | `7.0 / 2` |
| verify is clean but nothing moves | logic in a state that is never entered, or a typo'd state | check `initial:` and every `-> name` |

## Tools

- `twec verify file.twe`: JSON diagnostics. `twec fmt --in-place file.twe`: canonical format.
- `twec stdlib [--category NAME] [--json]`: the callable surface. `twec grammar --format ebnf`:
  the grammar.
- `twec mcp`: the same tools over MCP (`parse`, `verify`, `format`, `stdlib_lookup`,
  `apply_patch`) plus the full guide as the `twe://guide` resource.
- `twec debug file.twe`: a line-JSON debugger (breakpoints, stepping, variables).

## References

- [`references/primer.md`](references/primer.md): the full language primer (literals, units,
  state machines, entities, `visual` blocks, the stdlib map, a complete Snake). Read it before
  writing a game from scratch or when a construct here isn't enough.

## Related skills

- `twe-3d`: 3D entities (`look:`), procedural materials, lights, post-effects, the camera.
- `twe-ship`: `twec build` for the browser and desktop, assets, publishing.

## Version notes

Last verified 2026-11-21 against twec 0.1.0 at the web3d line (after Lanternfall, M12).

- `twec verify` reports `call-error.arguments`, `condition-always-true` / `-false`,
  `type-error.string-join` and `scope-error.wait` since 2026-11-21; older builds don't, so those
  bugs only show up when the line runs.
- The bytecode VM was removed in web3d-M1; `--vm` flags are no-ops or errors.
