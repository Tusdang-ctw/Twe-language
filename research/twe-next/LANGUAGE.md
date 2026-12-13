# Twe Next 0.1 — canonical language reference

This is an experimental, incompatible frontend and independent browser reference runtime, not a release of the original Twe compiler. Use `.twn`. All examples in this file refer to this exact version.

## Minimal game

```twn
game "Collect"
world 3d [16, 12]
var score = 0
actor hero
  at: [-4, 0]
  move: "player"
  color: "#54c8f4"
actor gem
  at: [0, 0]
  shape: "ball"
  color: "#ffda66"
hud "Score {score}"
on touch hero gem
  set score = score + 1
  remove other
  win
```

## Grammar and semantics

One statement per line; use exactly two spaces inside an `actor` or `on` block; no tabs, no inline comments, no nested blocks. Blank lines and lines beginning `#` are ignored. All property values and initial state are JSON literals. Names are case-sensitive ASCII identifiers; no duplicate state or actor names. `game` and `world` exactly once. Declarations can appear in any order; rules run in source order. No imports, user functions, arrays in state, arbitrary JavaScript, custom rendering code, or unrestricted loops in 0.1.

```ebnf
program    = { blank | comment | game | world | ground | var | actor | hud | rule } ;
game       = 'game ' string ;
world      = 'world ' ('2d' | '3d') ' ' json_pair ;
ground     = 'ground ' color ;
var        = 'var ' name ' = ' (number | 'true' | 'false') ;
actor      = 'actor ' name newline { '  ' field ': ' json_literal newline } ;
hud        = 'hud ' string ;
rule       = 'on ' event newline [ '  when ' boolean_expr newline ]
             { '  ' action newline } ;
event      = 'start' | 'tick' | 'every ' seconds | 'press ' key
             | 'touch ' actor_name ' ' actor_name ;
action     = 'set ' name ' = ' expr | 'remove ' ('self' | 'other')
             | 'spawn ' actor_name ' at [' number_expr ', ' number_expr ']'
             | 'message ' string | 'win' | 'lose' ;
```

World is centered on `[0,0]`; positions are `[x,z]` in both modes. `x` increases right, `z` increases down/forward toward the camera. World size `[width,depth]`; dimensions in 2..10000. Ground color optional default `#25364b`. Colors are quoted `#rrggbb`. Shape footprints use an axis-aligned bounding box even for balls. 3D has height in visuals but horizontal gameplay physics only.

### Actor properties (all optional)

| Field | Type/default | Meaning |
|---|---|---|
| `at` | `[0,0]` | initial x,z |
| `size` | `[1,1,1]` | width,height,depth; positive |
| `shape` | `"box"` | `"box"` or `"ball"` |
| `color` | `"#ffffff"` | visual tint |
| `move` | `"none"` | `"none"`, `"player"`, `"chase"` |
| `speed` | `4` | units/second, 0..1000 |
| `solid` | `false` | blocks moving actors |
| `grid` | `[1,1,1]` | integer columns, rows, positive spacing; each instance starts at `at + [column*spacing,row*spacing]`; use `[0,0,1]` for spawn-only types |

At most one player and 50,000 live/initial entities. A player type must have exactly one initial instance. `spawn` only non-player types. WASD/arrows move the player; chase moves toward the player. Normalized diagonals, axis-separated overlap collision and world bounds; no swept collision, pathfinding, jumping or vertical simulation. Initial placements can overlap; author must check that they are sensible. The browser R key and Restart button reset the game. Use moderate movement speed to avoid tunneling.

### Expressions

Numbers and booleans only. `dt` = 1/60 seconds, `time` = elapsed simulation seconds. Arithmetic `+ - * / %`, unary `-`; comparisons `== != < <= > >=` (one comparison per expression, combine with `and`); boolean `and or not`; parentheses. `abs(x)`, `min(a,b)`, `max(a,b)`, `clamp(x,lo,hi)`, `count("actor_name")`. Only `self.x`, `self.z`, `other.x`, `other.z` inside touch events. No chained comparisons, assignments inside expressions or casts. `when` must be boolean. `set` must preserve declared type. Division by zero can produce a runtime error; guard denominators. `count` returns live instances. Numeric remainder follows JavaScript remainder semantics (sign of dividend).

### Events and actions

- `on start`: once on initial load/reset, after actors spawn.
- `on tick`: once per 1/60 simulated second, after movement.
- `on every 1`: on period boundaries; seconds >= 1/60.
- `on press Space`: edge-triggered key press. Supported keys: Space, Enter, KeyW, KeyA, KeyS, KeyD, ArrowUp, ArrowDown, ArrowLeft, ArrowRight, KeyE, KeyQ, KeyF. Use R only for reset, not a rule.
- `on touch hero gem`: on entering overlap for each ordered actor pair, not every frame. `self` = hero instance, `other` = gem instance. If `when` is false at contact entry, it will not re-fire until separation and re-entry. Removal is immediate logically, cleaned at end of tick. Avoid same-type touch rules unless you intend both ordered pairs.
- Optional `when` first in rule; actions in order. `set` updates state immediately. `spawn type at [x,z]` creates an actor, `remove self/other` requires touch context. `message` changes the footer. `win`/`lose` stop simulation until reset. HUD interpolates `{state_name}` or `{time}`. No arbitrary HTML.

Rules are bounded (256 rules, 64 actions per rule, 100 expression nodes). Pairwise touch tests currently have a 2-million-pair safety limit per rule per tick; large collision-heavy worlds need a broad phase. Compiler validation checks names, types, literal shapes, valid fields, events and action arguments; it does not prove game completion or balance.
