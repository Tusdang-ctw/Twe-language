# Doc 06 — Twe Language Design Document (Formal Spec, v0.1-draft)

> The formal specification for Twe v0.1. Subject to revision until the implementation reaches Phase 3 of the roadmap.
>
> This document defines what Twe *is*. The other documents define why and how. When this document and another disagree, this one wins for v0.1; another iteration of the design loop will follow.

**Status:** draft. **Version:** 0.1.0-pre. **Last revised:** 2026-04-27.

---

## Table of contents

1. [Principles](#1-principles)
2. [Lexical structure](#2-lexical-structure)
3. [Grammar (EBNF)](#3-grammar-ebnf)
4. [Semantics](#4-semantics)
5. [Type system reference](#5-type-system-reference)
6. [Built-in types](#6-built-in-types)
7. [Standard library overview](#7-standard-library-overview)
8. [Error model](#8-error-model)
9. [Modules and scoping](#9-modules-and-scoping)
10. [Reserved words and operators](#10-reserved-words-and-operators)
11. [Future work](#11-future-work)

---

## 1. Principles

In strict priority order:

**P1. Game concepts are first-class.** `entity`, `state`, `visual`, `dialogue`, `particles`, `scene` are language constructs, not library calls.

**P2. One obvious way per concept.** Single inheritance, one method-call syntax, one looping construct family, one OOP idiom. Regularity benefits humans and LLMs equally.

**P3. No silent footguns.** Zero-indexed arrays, only `false` is falsy, dimensional units enforced, errors that suggest fixes.

**P4. AI-legible by design.** Predictable grammar (LL(1)-ish), structured diagnostics, round-trippable AST, no context-sensitive parsing.

**P5. Engine-native.** Twe's runtime is the engine's runtime. Engine objects are first-class Twe values, not opaque userdata.

When these principles conflict, lower-numbered ones win.

---

## 2. Lexical structure

### 2.1 Source encoding

Twe source files are UTF-8 encoded. Identifiers and string contents may contain any valid Unicode scalar value; keywords and operators are restricted to ASCII.

File extension: `.twe`.

### 2.2 Whitespace and indentation

Twe uses indentation to delimit blocks (Python-family). Indentation must be consistent within a block; mixing tabs and spaces in one file is a parse error.

The recommended indentation is **four spaces**. The compiler accepts any consistent unit.

A logical line ends at a newline that is not inside a parenthesized expression or a triple-quoted string. Backslash at end of line is **not** a line continuation; use parentheses for multi-line expressions.

### 2.3 Comments

```twe
# single-line comment

#: doc comment — attaches to the next declaration
#: can span multiple lines if they all start with #:

#-
  block comment for temporarily disabling code
  may not be nested
-#
```

### 2.4 Identifiers

```
identifier := letter (letter | digit | "_")*
letter     := "A".."Z" | "a".."z" | "_"
digit      := "0".."9"
```

Identifiers are case-sensitive. By convention:

- `snake_case` for variables, functions, fields.
- `PascalCase` for types, declarative-block names (`Sword`, `MeetMerchant`).
- `SCREAMING_SNAKE` for compile-time constants only.

### 2.5 Literals

#### 2.5.1 Numeric literals

```
int_literal    := digit+
float_literal  := digit+ "." digit+ ([eE] [+-]? digit+)?
hex_literal    := "0x" hex_digit+
binary_literal := "0b" ("0" | "1")+
```

Examples: `42`, `3.14`, `1.5e-3`, `0xFF`, `0b1010`.

Underscores are allowed as digit separators: `1_000_000`, `0xFF_FF`.

#### 2.5.2 String literals

```
string_literal      := '"' (escape | char)* '"'
multiline_literal   := '"""' any* '"""'
interp_literal      := '"' (escape | char | "{" expr "}")* '"'
```

Examples: `"hello"`, `"line1\nline2"`, `"hi {name}"`, `"""multi\nline"""`.

Escape sequences: `\n \r \t \\ \" \{ \u{1F600}` (Unicode escape).

#### 2.5.3 Boolean and nil literals

`true`, `false`, `nil`.

Only `false` is false: `0`, `""`, `nil` and `[]` are true in a condition. `twec verify` warns
when a condition can never be false (`condition-always-true`, §8.2a).

#### 2.5.4 Range literals

```
range_literal := expr ".." expr        # inclusive
              | expr "..<" expr         # exclusive end
```

Examples: `10..15` (inclusive 10–15), `0..<count` (exclusive end). Type is `range of T` where `T` is the type of the bounds.

#### 2.5.5 Percent literals

```
percent_literal := number "%"
```

Examples: `5%`, `25.5%`. Type is `percent`. `5%` is *not* equal to `0.05`; conversion is explicit via `.as_fraction()`.

#### 2.5.6 Unit literals

Twe has built-in dimensional units. The unit is part of the literal token.

```
unit_literal := number unit_suffix

unit_suffix :=
  | "s" | "ms" | "min" | "h"          # duration
  | "m" | "cm" | "mm" | "km" | "px"   # length
  | "kg" | "g" | "mg"                 # mass
  | "deg" | "rad"                     # angle
  | unit_suffix "/" unit_suffix        # compound (e.g., m/s)
```

Examples: `0.5s`, `200ms`, `5m`, `30cm`, `100px`, `90deg`, `5 m/s`, `60 deg/s`.

The space before the unit is optional but allowed for compound units (`5 m/s` and `5m/s` both parse). Compound units are composed at the type level (see §6).

#### 2.5.7 Tuple literals

```
tuple_literal := "(" expr ("," expr)* ","? ")"
```

Examples: `(1, 2)`, `(x, y, z)`, `(0, 4, -8)`.

A 1-element tuple is written `(x,)` (trailing comma) to disambiguate from grouping.

**Vectors and colours** *(2026-11-04)*. A tuple can know what it stands for:
- `vec3(...)` makes a **vector**, and so do the builtins that return positions and directions (`camera.project` / `camera.ground_point` / `camera.ray`, `math.cross`; `math.normalize` keeps its argument's kind).
- The `color.*` constants and constructors (`color.from_hex`, `color.hsv`, `color.lerp`, `color.lerp_linear`, `color.to_linear`, `color.to_srgb`) make a **colour**.
- A tuple literal is **plain**.

The kind is invisible except where mixing the two would be a bug:

| Operation | Result |
|---|---|
| `+` / `-` of two tuples | a plain side takes the other's kind; two vectors or two colours keep theirs; a vector and a colour are an error |
| tuple `*` / `/` number | keeps the tuple's kind |
| `mix(a, b, t)` | as `+` |
| a vector where a colour goes (`color:`, a look's `tint:` / `glow:`, `color.*` arguments) | error |
| a colour where a 2D position goes (`at:`, `size:`) | error |
| `==`, display, `.x` / `[i]`, `save.*` | ignore the kind |

```twe
let p = vec3(1, 2, 3)
p + (0, 1, 0)            # a vector
color.red * 0.5          # a colour
(0.2, 0.4, 0.6)          # plain: fine as a colour or a position
p + color.red            # error: can't add a vector (from `vec3`) and a colour (from `color.*`)
```

Only a value that *came from* `vec3` or `color.*` is checked, so a plain tuple never errors where it didn't before (the "no false positives" rule, `docs/02`). The check is at run time.

**`twec verify` reports the certain cases** before anything runs (`src/kind_check.rs`):
- **What it reports.** `kind-error.mix` for `+` / `-` / `mix` of a vector and a colour; `kind-error.argument` for a vector passed where a builtin or a look's `tint:` / `glow:` wants a colour, or a colour where a builtin wants a 2D position.
- **What it knows.** Only kinds it can be sure of:
  - `vec3(...)`, `math.cross`, `math.normalize(x)` (as `x`), `color.<constant>` and the `color.*` constructors;
  - arithmetic over those;
  - a name bound by exactly one `let` / `var` in the file, never assigned and never a parameter, field or loop variable.
- **What it ignores.** Everything else is unknown and never reported. That covers parameters, reassigned names, fields and anything a program redefines (`vec3`, `color`, ...). `visual` / `particles` blocks are skipped (WGSL types).

So a program that verifies clean can still hit the run-time check through values `verify` couldn't follow, but `verify` never flags a program that runs. Quaternions are not tuples at all (a `quat` value, §7.2), so they can't be mixed up with either. Design note: [`changes/2026-11-04-web3d-gemini-critique-fixes.md`](changes/2026-11-04-web3d-gemini-critique-fixes.md).

### 2.6 Keywords

See §10 for the full list.

---

## 3. Grammar (EBNF)

This grammar is informal EBNF. The parser is hand-written recursive descent; this serves as the contract.

### 3.1 Top level

```
program := statement*

statement :=
  | var_decl
  | function_decl
  | declarative_block
  | event_handler
  | type_alias
  | import_decl
  | expression
  | assignment
  | control_flow
  | "return" expr?
  | "yield" expr?
```

### 3.2 Declarations

```
var_decl       := ("let" | "var") identifier (":" type)? "=" expr
                 # `let` is immutable; `var` is mutable

function_decl  := "function" identifier "(" param_list? ")" ("->" type)? ":" block

param_list     := param ("," param)*
param          := identifier (":" type)? ("=" expr)?

type_alias     := "type" identifier "=" type

import_decl    := "import" module_path ("as" identifier)?
                | "from" module_path "import" identifier ("," identifier)*
module_path    := identifier ("." identifier)*
```

### 3.3 Declarative blocks

These are the heart of Twe. A declarative block is a top-level form whose name and contents the runtime treats as data + behavior.

```
declarative_block :=
  block_keyword identifier ("extends" identifier)? ":" indented_block

block_keyword :=
  | "entity" | "item" | "modifier" | "inventory"
  | "ai" | "state"
  | "visual" | "particles"
  | "scene" | "tilemap"
  | "dialogue"
  | "save"

indented_block := INDENT (field | method | nested_block)* DEDENT

field          := identifier ":" type? "=" expr
                | identifier ":" type
                | identifier "?:" type            # optional field

method         := "function"? identifier "(" param_list? ")" ":" block
                | event_handler

nested_block   := "state" identifier ":" indented_block
                | "choice" ":" indented_block
                | "every" duration ":" block
                | look_block                      # entity only (§4.9a)

look_block     := "look" ":" INDENT (look_key ":" expr NEWLINE)+ DEDENT
look_key       := "mesh" | "tint" | "scale" | "facing" | "material"   # closed set
```

V0.1 ships with **six** core block keywords: `entity`, `state`, `visual`, `particles`, `scene`, `dialogue`. The other forms (`item`, `inventory`, `ai`, `tilemap`, `save`) are stdlib-defined patterns that desugar to `entity` plus convention. They may be promoted to keywords in v0.2 once their semantics are stable.

### 3.4 Event handlers

```
event_handler := "on" event_pattern ":" block

event_pattern := identifier ("." identifier)* ("(" param_list? ")")?
              | predicate_expression

predicate_expression := expr "<" expr | expr ">" expr | ...
                       # e.g., "on hp < 20%:"
```

### 3.5 Expressions

```
expr := assignment_expr

assignment_expr := unary_expr (assign_op assignment_expr)?
assign_op       := "=" | "+=" | "-=" | "*=" | "/="

binary_expr := primary (binary_op primary)*
binary_op   := "+" | "-" | "*" | "/" | "%" | "^"
            | "==" | "!=" | "<" | ">" | "<=" | ">="
            | "and" | "or" | "not"
            | ".." | "..<"

# `and` / `or` are value-returning short-circuit (Python-like): they return
# one of their operands, not a strict Bool. `not` returns strict Bool.
# Combined with Principle 3 (only `false` is falsy), this means
# `count or default` returns `count` even when `count == 0` — the
# Lua/JS/Python footgun does not apply here. See
# docs/changes/2026-04-28-or-and-keep-value-returning.md.

unary_expr  := ("-" | "not") unary_expr | postfix_expr
postfix_expr := primary postfix*
postfix      := "." identifier
             | "(" arg_list? ")"
             | "[" expr "]"
             | "?"                     # optional unwrap, e.g., maybe_thing?

arg_list     := arg ("," arg)* ","?
arg          := expr                   # positional
             | identifier ":" expr     # keyword (must follow all positional)

primary :=
  | literal
  | identifier
  | "(" expr ")"
  | tuple_literal
  | list_literal
  | map_literal
  | block_literal
  | lambda
  | "self" | "super"

block_literal := identifier "{" field_init ("," field_init)* "}"
field_init    := identifier ":" expr

lambda := "fn" "(" param_list? ")" ("->" type)? ":" (block | expr)
```

### 3.6 Control flow

```
control_flow :=
  | if_expr
  | while_loop
  | for_loop
  | wait_stmt
  | every_block
  | match_expr
  | transition

if_expr  := "if" expr ":" block ("elif" expr ":" block)* ("else" ":" block)?
while_loop := "while" expr ":" block
for_loop := "for" identifier "in" expr ":" block
wait_stmt := "wait" expr             # expr must be Duration
every_block := "every" expr ":" block
match_expr := "match" expr ":" INDENT (match_arm)+ DEDENT
match_arm := pattern ":" block
transition := "->" identifier        # state transition; only legal inside `state`
spawn_stmt := "spawn" (identifier ".")? identifier ("at" expr)?   # module.Class: Lanternfall E5
# Lanternfall G0: the same form is also an expression (a primary), whose
# value is the new entity: `let shot = spawn Bullet at muzzle`.
```

### 3.7 Type expressions

```
type :=
  | identifier ("<" type ("," type)* ">")?
  | "(" type ("," type)* ")"            # tuple type
  | type "?"                              # optional
  | type "|" type                         # union
  | "list" "of" type
  | "map" "of" type "=>" type
  | "set" "of" type
  | "fn" "(" type ("," type)* ")" "->" type
```

---

## 4. Semantics

### 4.1 Evaluation model

Twe has eager evaluation. Expressions are evaluated left to right. Function arguments are evaluated before the call. Short-circuit operators (`and`, `or`) skip their right operand when the left determines the result.

### 4.2 Variables and scoping

- **`let`** declares an immutable binding.
- **`var`** declares a mutable binding.
- **Scoping is lexical** *(enforced since web3d-M1, 2026-09-28 — before that the tree-walker resolved names dynamically; see [`changes/2026-09-28-web3d-m1-lexical-scoping.md`](changes/2026-09-28-web3d-m1-lexical-scoping.md))*:
  - Every **function, method, dialogue and event-handler body** (`on update`, `on render`, `every`, `on <predicate>`, `on key_press`, a state's entry / exit body, `on Class.death`) has its own locals. Parameters and `let` / `var` inside it vanish when it returns. A body never sees another body's locals — a callee cannot read its caller's parameters.
  - **Blocks** (`if` / `elif` / `else`, `while`, `for`, `then`, `choice` branches, list comprehensions) nest: a name declared in a block is not visible after the block ends.
  - **Top-level** `let` / `var`, functions, declarations and imports are the module's globals, visible everywhere in the file regardless of order.
  - Inside an `entity` / `scene` / … declaration, its **fields and methods** (and its parents') are visible by bare name, after locals.
  - Lookup order inside a body: locals → `self` fields → module globals → builtins.
- `name = value` **updates an existing binding**; assigning an undeclared name is an error (`let` / `var` introduce names).
- **Re-declaring a visible name** with `let` / `var` — an earlier local of the same body, a field of the enclosing entity inside its methods, or a global from a top-level block — is an error. *(Stricter than this section's original draft, which allowed shadowing across nested blocks: shadowing a field with a local is how `hp -= 1` silently misses the entity. Principle 3.)* `for` and comprehension variables may shadow; the shadowed binding is restored when the loop ends.
- Scope errors are reported **before the program runs** (and by `twec verify`), not when a branch finally executes.
- Engine-provided ambient values (`time`, `key`, `key_press`, `mouse_held`, `gamepad`, …) are builtins installed by the stdlib. *(The `global` keyword this section once described was never implemented.)*

### 4.3 Functions

Functions are first-class values with exactly one return value (which may be a tuple). A function sees its own parameters and locals plus its module's globals (§4.2); it does **not** capture the locals of an enclosing function.

`return` is only valid in a `function` or a method body. In top-level code, an event handler (`on update`, `on render`, `on Class.death`), a state body or handler, or a dialogue it is an error. `twec verify` reports it (`scope-error.return`, web3d-M5); before that, it was reported only when the `return` ran. Four shipped examples crashed that way: `tetris` on every hard drop, and the netplay demos while waiting for a peer.

```twe
function add(a: int, b: int) -> int:
    return a + b

let result = add(2, add(1, 2))   # 5
```

*Not implemented: lambdas (`fn(x) -> …`) and closures. Nothing in the examples requires them; they would re-enter with a design note if one does.*

### 4.4 Method dispatch

Methods are functions declared inside a declarative block. They receive `self` implicitly.

```twe
entity Sword:
    damage: int = 10
    function attack(target: Entity):
        target.hp -= self.damage
```

There is no separate operator for method calls. `sword.attack(goblin)` works because `attack` is defined on `Sword`. There is no `:` vs `.` distinction.

### 4.5 Inheritance

Single inheritance via `extends`. A child block inherits all fields and methods of its parent. Methods can be overridden; `super.method(...)` calls the parent's version.

There are no abstract types, interfaces, or traits in v0.1.

### 4.6 Coroutines (fibers)

Twe has transparent coroutines. Any function that contains `wait`, `every`, or `yield` automatically runs as a fiber. There is no `async` / `await` distinction.

```twe
function play_intro():
    say "Welcome."
    wait 2s
    say "To Twe."
```

This function is a fiber. Calling it yields control back to the scheduler at each `wait` and `say` (which has implicit input-wait). The scheduler resumes the fiber when the wait completes.

Fibers cannot escape their declaring scope (no first-class fiber values in v0.1; this may relax in v0.2).

**v0.1 implementation status (Phase 5 task 2).** `wait <duration>` is implemented as a *direct* statement of a state's on-entry body in **both backends**:

- **Tree-walker:** the runtime stores a resume index + remaining seconds on the instance; `tick_scene` decrements the timer and resumes the body when it elapses.
- The suspended body's local variables are parked on the fiber and restored on resume, so locals survive a `wait` (web3d-M1). *(A bytecode-VM implementation also existed until web3d-M1 removed the VM.)*

While suspended, the state's `every`-clocks and `on update(dt):` are paused — the state is "asleep" until the wait fires. Outstanding work (later Phase 5 sessions): function-body `wait`, fiber-backed `every` rewrite, `wait` inside `dialogue`. Using `wait` outside a state on-entry surfaces a clear error (compile-time on the bytecode VM, runtime on the tree-walker) pointing at the limitation.

### 4.7 Events

The `on <event>:` form registers an event handler. There are three event kinds:

1. **Frame events:** `on update(dt):`, `on render():`. Fire every frame.
2. **Predicate events:** `on hp < 20%:`. Fire when the predicate transitions from false to true.
3. **Named events:** `on enemy.death(e):`. Fire when something publishes that event.

Handlers are scoped:

- At the top level, they run for the entire program.
- Inside a `state` block, they run only while in that state and are deregistered on state exit.
- Inside an `entity` declaration, they run for the lifetime of that entity instance.

### 4.7a Every-clock catch-up (v0.1)

Each `every <duration>:` clock keeps a per-instance accumulator. When `tick_frame(dt)` runs, the runtime adds `dt` to every active accumulator and fires the clock body once for every full interval that has accumulated, capped at **8 fires per clock per frame**. If the cap is hit, the accumulator is reset to zero so the backlog doesn't compound. This means: (1) at the normal 60fps frame rate, every-clocks fire exactly as expected; (2) after a brief stall, a small backlog catches up; (3) after a long pause (debugger, alt-tab), the runtime drops the missed time rather than freezing for catch-up.

### 4.8 State machines

A `state` block inside an `ai` declaration (or any container that supports states) defines a state machine.

```twe
ai Goblin:
    initial: idle

    state idle:
        on player.within(8m): -> alert

    state alert:
        wait 0.5s
        -> chase
```

Semantics:

- Exactly one state is active at a time.
- Entering a state runs its body top-to-bottom.
- Event handlers (`on ...`) inside a state are active only while in that state.
- `every <duration>:` blocks are scheduled when entering, cancelled on exit.
- `-> <state>` transitions immediately. Code after the transition is dead.
- Statement-level `wait` inside a state suspends without leaving the state.
- `<action> then <body>` (Example 10) sequences a timed action: it evaluates `<action>` (an expression yielding a duration — e.g. a call like `telegraph(...)` that returns `0.5s`, or a literal `0.5s`), waits that duration, then runs `<body>`. It is `wait <action>` followed by the body, so — like `wait` — it only suspends inside a state on-entry body, and it runs on the tree-walker, Twe's only runtime. Distinct from `;`/newline (immediate) and from a bare `wait` (which doesn't bind a preceding action).
- `on <predicate>:` registers an edge-triggered handler scoped to the state. The runtime evaluates the predicate each frame and fires the body on the false → true transition. The body is *not* re-fired while the predicate stays true (Phase 5 task 4 — both backends ship this).

#### 4.8a Lifecycle hooks: `on enter:` / `on exit:`  *(Snake NP9)*

A state may declare explicit entry/exit hooks:

```twe
state alert:
    on enter:
        sound.play("alarm.wav")
    every 100ms:
        scan_for_player()
    on exit:
        sound.stop(alarm)
```

- **`on enter:`** runs when the state becomes active. It is *the same on-entry mechanism* as the bare state body — both run on entry, in source order — so there is one entry concept, not two (Principle 2). Use `on enter:` purely to separate entry code visually from the handlers when a state has many.
- **`on exit:`** runs when the state is left, immediately *before* the next state's entry, so cleanup observes the state it's leaving as still active. It is synchronous — it cannot `wait`, and a `-> <state>` raised inside it is ignored (exit is cleanup, not control flow). It does not run on the initial state's first activation (there is no prior state to leave).

`on exit:` runs on the tree-walker, Twe's only runtime since web3d-M1 removed the bytecode VM. `on enter:` lowers into the on-entry body.

### 4.9 Visual blocks

A `visual` block compiles to GPU shader code (WGSL). It has up to three methods:

| Method | Returns | Used |
|---|---|---|
| `pixel(uv, time) -> color` | a colour | fullscreen (`twec play_visual`), or as a mesh's colour (§4.9a) |
| `surface(uv, time, pos, normal) -> material` *(web3d-M7)* | `material(...)` | as a mesh's whole surface (§4.9a) |
| `displace(uv, time, pos, normal) -> vec3` *(web3d-M7)* | an `(x, y, z)` offset | moves a mesh's vertices (§4.9a) |

A visual has `pixel` or `surface`, not both, and optionally `displace`.

```twe
visual MyEffect:
    pixel(uv, time) -> color:
        return (uv.x, uv.y, 0, 1)

visual Lava:
    surface(uv, time, pos) -> material:
        let crack = 1 - smoothstep(0.0, 0.07, math.abs(noise((pos.x, pos.z) * 3)))
        return material(albedo: (0.07, 0.06, 0.06), roughness: 0.9, emission: (1.0, 0.35, 0.05) * crack * 4)

    displace(uv, time, pos, normal) -> vec3:
        return normal * noise((pos.x, pos.z) * 4) * 0.06
```

**Inputs.** The parameters are positional, and their names are yours:
- `uv`: the mesh's texture coordinates, `(u, v)`, 0 to 1 (fullscreen: the screen, origin top-left). Patterns in `uv` stay attached to a moving mesh.
- `time`: simulation time in seconds (the sum of every tick's `dt`, so replays match).
- `pos`: the point's world position, `(x, y, z)`. Patterns in `pos` line up across meshes (floors, terrain, water) but stay put while a mesh moves.
- `normal`: the world-space unit normal, facing the viewer on the back of a two-sided surface.

`surface` and `displace` may leave off trailing inputs they don't use: `surface(uv, time)` is fine.

**`material(...)`** takes named arguments only, each optional:

| Output | Value | Default |
|---|---|---|
| `albedo` | colour `(r, g, b)` or `(r, g, b, a)`; alpha below 0.5 cuts the surface out | white |
| `normal` | world-space direction (normalized for you) | the `normal` input |
| `roughness` | number, 0 (mirror) to 1 (matte) | 0.5 |
| `metalness` | number, 0 (dielectric) to 1 (metal) | 0 |
| `emission` | colour `(r, g, b)`; values above 1 glow brighter than white | black |

`material(...)` is only valid as what `surface` returns. Colours are written as everywhere else in Twe (sRGB), and a single number stands for a grey.

**The GPU subset.** Inside a visual body:
- `let`, `if` / `elif` / `else`, `return`, and `if` expressions;
- numbers, bools and 2- to 4-tuples (vectors), with arithmetic, comparisons and swizzles (`uv.x`, `c.rgb`); a number combines with a tuple component-wise;
- `color.<name>` constants and `math.pi`;
- calls: `smoothstep`, `mix`, `noise((x, y))`, and `math.` `abs`, `sqrt`, `floor`, `ceil`, `min`, `max`, `sin`, `cos`, `smoothstep`, `mix`, `noise`, and *(web3d-M7)* `clamp`, `mod`, `atan2`, `dot`, `cross`, `length`, `normalize`. Each means what it does on the CPU (`math.mod` is Euclidean, `math.normalize` leaves a zero vector alone).

Not allowed: assignment, loops, strings, lists, indexing, other calls, named arguments (except to `material`), `wait`, `spawn`, I/O. Types are checked too: a tuple where `roughness` wants a number is an error.

**Diagnostics.** `twec verify` reports every problem as `visual-error`, with a fix suggestion where there is one (a misspelt `material` output gets "did you mean"). A program whose visual fails the checks doesn't run.

### 4.9a Looks  *(web3d-M3; 3D only)*

An `entity` may contain one `look:` block: how the runtime draws it. Every live entity whose class has a look is drawn each frame at its `pos`, which must be a `vec3`. No script runs per drawn entity unless a key reads the entity's own state. Design note: [`changes/2026-09-28-web3d-m3-look-block.md`](changes/2026-09-28-web3d-m3-look-block.md).

```twe
entity Enemy:
    var pos = vec3(0, 0, 0)
    var hurt = false
    look:
        mesh: "cube"
        scale: 0.35
        tint: if hurt: color.white else: color.red
```

| Key | Value | Default |
|---|---|---|
| `mesh` | `"cube"`, `"sphere"`, or a `.glb` path | `"cube"` |
| `tint` | color `(r, g, b)` or `(r, g, b, a)` | white |
| `scale` | number (uniform size), or *(Lanternfall E3)* a `vec3` per-axis scale | `1.0` |
| `facing` | number: yaw in radians about +Y; `0` faces +Z, and `math.atan2(dx, dz)` faces the direction `(dx, dz)` | `0` |
| `material` | a `visual` block (§4.9) | none (the plain lit surface) |
| `rotation` *(Lanternfall E3)* | a `quat` (§7.2 `quat.*`): a full orientation, applied after `facing` | none |
| `glow` *(Lanternfall E3)* | number (white) or colour `(r, g, b)`: emission added to the lit surface, in the `emission:` convention — above 1 it is HDR and blooms | `0` |
| `attach` *(2026-11-04)* | an entity, or `nil`: draw this look in that entity's frame (below) | `nil` (drawn at `pos`) |
| `offset` *(2026-11-04)* | a `vec3` in the attached entity's frame: +Z its front, +Y up, +X its left | `vec3(0, 0, 0)` |

**Tilt, stretch, flash** *(Lanternfall E3)*. The draw's transform is `position + facing_yaw * rotation * (scale * vertex)`, the same in every pass (main, shadows, ambient occlusion, culling, transparency sorting), and normals stay perpendicular under a non-uniform scale:

```twe
entity Tracer:
    var pos = vec3(0, 0, 0)
    var dir = vec3(0, 0, 1)
    var age = 0.0
    look:
        mesh: "cube"
        scale: vec3(0.05, 0.05, 3.0)          # a thin beam, 3 m long
        rotation: quat.look_along(dir)        # pointing where it was fired
        glow: (4.0, 3.0, 1.0) * (1.0 - age * 10.0)   # bright, fading

entity Bot:
    var pos = vec3(0, 0, 0)
    var hurt = 0.0                            # set to 1 on a hit, decays in update
    look:
        mesh: "assets/bot.glb"
        glow: hurt * 3.0                      # a white hit flash
```

**Attachment** *(2026-11-04)*. `attach:` draws a look on another entity: a gun in a hand, a hat on a head, a turret on a tank.

```twe
entity HeldGun:
    var owner = nil
    look:
        mesh: "assets/pistol.glb"
        attach: owner
        offset: vec3(-0.12, 0.86, 0.42)   # right of centre, chest high, in front
```

- **Where it is drawn.** The parent's place is where its look draws it: `at = parent.at + parent_orientation * offset`. The orientation is the parent's `facing` and `rotation` followed by the child's own, so a child's `facing: 0` points where its parent points.
- **Scale is not inherited.** An attachment is a rigid mount: a squashing body doesn't squash its gun.
- **The parent.** Any entity:
  - with a look, the place that look is drawn, including its own `attach:` (chains work, in any spawn order);
  - with no look, its `pos`, unturned.
- **The child's `pos`.** It doesn't place the draw while attached, and needn't exist. `attach: nil` draws the look at the entity's own `pos`, as if the key weren't there.
- **Despawns.** When the parent is despawned the child isn't drawn. The child stays alive: despawn it from its `update` if it should go too.
- **Only the drawing moves.** Fields, physics and `entities.near` see the child's own `pos`. Attached looks are evaluated for each entity, each frame.
- **Errors.** `offset:` without `attach:` is refused when the class is defined. `attach:` with a value that isn't an entity is refused at draw time. So is an entity attached to itself, or a chain more than 16 deep.

**Materials.** With `material: Fire`, the visual (§4.9) is the mesh's surface, evaluated on the GPU for every pixel the mesh covers:
- **`pixel`:** the colour is the surface's albedo, on the plain surface (roughness 0.5, not metal).
- **`surface`** *(web3d-M7)*: every output of `material(...)`: albedo, normal, roughness, metalness, emission.
- **Either way** the albedo is multiplied by `tint` (emission isn't), and the surface is lit like any other: sun, shadows, point lights, image-based lighting, ambient occlusion, reflections.
- **Cut-outs:** albedo alpha below 0.5 is cut out, so a visual can shape the mesh; a flame on a quad is the typical use. Shadows still use the whole mesh.

**Displacement** *(web3d-M7)*. A visual with `displace` moves each of the mesh's vertices by the returned world-space offset:
- **Everywhere:** the main passes, the shadows (sun and point lights) and ambient occlusion all see the displaced shape.
- **Lighting follows it.** The normal is rebuilt from the displaced surface: displacement is also sampled a centimetre away along the surface, in `pos`. So an offset that varies with `pos` lights correctly; one that varies only with `uv` keeps the mesh's normals (bend them with `material(normal: ...)`).
- **Only vertices move.** The detail you get is the mesh's: a cube has 8 corners, the built-in sphere 16 × 24 segments. Displace a dense mesh (a grid `.glb`) for waves or terrain.
- **Culling doesn't know.** A mesh is culled by its undisplaced bounds, so keep offsets small next to the mesh, or it may vanish at the screen's edge.

A visual that fails the checks (`twec verify`) is an error when a look first uses it.

- **The key set is closed.** `twec verify` reports:
  - an unknown key (`look-error.unknown-key`, with a rename fix when one key is close);
  - a duplicate key (`look-error.duplicate`);
  - a literal mesh that is neither a shape nor a `.glb` path (`look-error.mesh`).

  The runtime rejects the first three when the class is defined.
- **Scope.** Key expressions resolve like a method body: fields and `self` are visible, as are globals.
- **Evaluation.**
  - A key that reads `self`, a field, or calls anything is evaluated for each entity, each frame.
  - Any other key is evaluated once per class per frame. It can read globals, so it can change over time, but not per entity.
  - Both give the same result as evaluating every key for every entity. The split only removes redundant work.
- **Inheritance.** Keys merge along `extends`: a subclass overrides individual keys.
- **What is drawn.** Live entities are drawn, including while paused; despawned ones are not. The top-level `on render():` still runs and draws alongside looks. Per-entity `render()` methods are not called in 3D.
- **Colour.** Tints (and `cube()` / `sphere()` colours) are sRGB, as picked in any colour tool; the renderer decodes them to linear light before shading.
- **One colour form everywhere** *(2026-11-21)*. Every colour parameter takes `(r, g, b)` (alpha 1) or `(r, g, b, a)` and refuses a `vec3`. Before, `cube` / `sphere` / `mesh` / `mesh_textured` / `cube_textured` and `light.add` / `light.set` / `light.ambient` took only 4-tuples (`stdlib::rgba_of`), so `cube(color: (0.5, 0.4, 0.2))` failed where `rect(color: (0.5, 0.4, 0.2))` and a look's `tint:` worked.
- **glTF materials** *(web3d-M7)*. A `.glb` is drawn with its own materials, per primitive, as glTF 2.0 defines them. The tint multiplies the base colour.
  - **Core:** metallic-roughness PBR; base colour, metal-rough, normal, occlusion and emissive textures; vertex colours; alpha modes (opaque, mask, blend); double-sided.
  - **Texture and emission extensions:** `KHR_texture_transform`, `KHR_materials_emissive_strength`.
  - **Layered-material extensions:**
    - `KHR_materials_ior` and `KHR_materials_specular`;
    - `KHR_materials_clearcoat` (a lacquer layer with its own roughness and normal map);
    - `KHR_materials_sheen` (cloth and velvet);
    - `KHR_materials_iridescence` (thin films: soap, oil, anodised metal);
    - `KHR_materials_transmission` with `KHR_materials_volume` (glass and liquids: what's behind refracts through, blurs with roughness and is absorbed by coloured volumes).
  - **Not read yet:** `KHR_materials_anisotropy` (drawn as an isotropic surface), KTX2 / Basis Universal textures and meshopt-compressed geometry.
  - **Extension texture limit:** a material can use up to four distinct textures across the layered extensions. More is reported and the rest ignored; no Khronos sample needs more.
- **Animated meshes** *(web3d-M4)*. A skinned `.glb` plays the clip `mesh_anim` selects for that mesh path; every entity drawing the mesh shares it, unless it has its own (Lanternfall E4, below). `survive3d`'s hero:

  ```twe
  mesh_anim.play("assets/hero.glb", "walk", true)   # clip by name, looping; changing the clip crossfades (web3d-M11)
  mesh_anim.advance(dt)                              # move every playing clip on by dt (call each tick)
  mesh_anim.blend("assets/hero.glb", "idle", "walk", 0.5)  # hold a 2-clip blend (e.g. walk↔run by speed)
  mesh_anim.blend_space("assets/hero.glb", ["idle", "walk", "run"], [0.0, 3.2, 6.5], speed)  # 1-D locomotion blend
  mesh_anim.set_crossfade("assets/hero.glb", 0.2)   # crossfade length for play() changes (default 0.15 s; 0 = hard switch)
  mesh_anim.current("assets/hero.glb")              # the playing clip's name
  mesh_anim.stop("assets/hero.glb")                 # back to the rest pose
  ```
  web3d-M11 s1: `play()` now **crossfades** from the current clip to the new
  one over `set_crossfade` seconds (default 0.15), so walk→idle→attack blends
  smoothly instead of popping. The outgoing clip keeps animating on its own
  time during the fade.

  web3d-M11 follow-on: `blend_space(mesh, clips, stops, value)` is a **1-D
  blend space** — clips at ascending `stops` (idle@0, walk@3.2, run@6.5), and
  a `value` (say the ground speed) picks the two bracketing clips and the
  weight between them, continuously. Unlike `play()` it never resets or
  pops when `value` crosses a stop, and the two active clips share one clock
  so the gaits stay foot-synced. It reduces to the 2-clip `blend`, so it costs
  the renderer nothing extra. Call it each tick with the current `value`.

  Clips advance only through `mesh_anim.advance`, so a paused game's models hold still and replays match.

  **Per-entity animation** *(Lanternfall E4)*. Every `mesh_anim.*` call also takes an **entity** in place of the mesh path. The entity then has its own animation, its own clip, clock, crossfade and blend, and its look is posed by it, apart from every other entity drawing the same mesh:

  ```twe
  entity Bot:
      var pos = vec3(0, 0, 0)
      var speed = 0.0
      look:
          mesh: "assets/bot.glb"
      function update(dt):
          mesh_anim.blend_space(self, ["idle", "run"], [0.0, 5.0], speed)

  on update(dt):
      mesh_anim.advance(dt)       # moves every mesh's and every entity's animation
  ```

  - An entity's animation lives on the entity and goes away with it. `mesh_anim.stop(entity)` returns it to the mesh's shared animation.
  - Entities without one keep sharing the mesh's: the mesh-path form is unchanged.
  - An animated entity is drawn on the per-entity path, so its other look keys are evaluated per entity too.
  - **Rendering:** each pose's joint matrices go into one storage buffer per frame (the joint palette). Every skinned instance reads its own pose from it, so 40 bots in 40 poses are still one draw. 40 skinned heroes cost about 0.25 ms of CPU per frame natively (`tests/render_bench.rs::render_animated_crowd`).
  - Morph targets still follow the mesh's shared animation.
- **In the 2D player** (`twec play`), a program that declares a look is refused at startup with an error pointing at `twec play3d` / `twec build --target web`, until the 2D player moves onto the kernel (web3d-M6).

### 4.10 Particles

A `particles` block declares an emitter. The runtime instantiates particles up to `count`, runs `on_spawn(p)` once per particle, and `on_update(p, dt)` every frame.

Each particle has implicit fields: `pos`, `velocity`, `color`, `size`, `age` (in seconds), `age_ratio` (`age / lifetime`).

**v0.1 implementation status:** the declarative block is in. `count` (int, default 16) and `lifetime` (float seconds, default 1.0) are read at spawn time; `on_spawn(p)` and `on_update(p, dt)` are called per particle if defined. The runtime ages each particle (`age += dt`, `age_ratio = age / lifetime`) every frame and despawns the emitter when no particles are left. Default rendering draws each particle as a `draw_circle(p.pos, p.size, p.color)` — define `function render():` on the particles block to override. `emit_pattern` and keyword args are deferred until F1 (per the Phase 2 frustration list).

**In 3D (web3d-M7, [note](changes/2026-09-30-web3d-m7-gpu-particles.md)):**

- **GPU or CPU.** On a 3D host, a block whose bodies the GPU can run is compiled to WGSL and simulated and drawn by the GPU, a million particles at a time. Any other block runs on the CPU exactly as above and is drawn the same way.
- **What the GPU runs.** A body can use:
  - `let` locals, `if`, and `return`;
  - assignments, plain and compound, to `p.pos` / `p.velocity` / `p.color` / `p.size` or to locals;
  - number and tuple arithmetic (tuple ± tuple, tuple × number, tuple / number), comparisons and `and` / `or` / `not`, and `if … else` expressions;
  - `vec3(...)`, `random.float()`, `color.<name>` and `math.pi`;
  - `math.abs/min/max/clamp/mod/floor/ceil/sqrt/sin/cos/atan2/dot/cross/length/normalize/mix`, `smoothstep` and `noise`;
  - the block's own fields whose defaults are literals.
- **What sends a block to the CPU:**
  - globals, `print`, loops, or a `render()` override;
  - setting `p.age` / `p.lifetime`;
  - a division both of whose sides may be integers (write `2.0`, not `2`).
- **`collide: true`** (a field) bounces particles off whatever the camera sees, using the depth buffer.
- **`size`** is a radius in world units, default 0.1.
- **Randomness.** Particle bodies draw `random.float()` from their emitter's own random stream, on the CPU as well: spawning particles never changes the script's random numbers, so replays match whichever path a block takes.
- **`twec verify` says when a block will run on the CPU** *(web3d-M7 session 16)*, as a `particles-cpu` warning naming the reason. The CPU path is fine for a few hundred particles and ruinous for a million: a block reading one script global dropped the stress scene to 0.5 fps before this warning existed. Put such values in the block's own fields (`extent: 316.0`).
- **Headless** (`twec run`, the test and eval harnesses): nothing draws, so a block that would run on the GPU only ages its emitter, as on a 3D host, and its particles aren't simulated. Such a block is pure (no globals, no output), so nothing a script can observe changes. Blocks that stay on the CPU run as before.

### 4.10a Dialogue runtime (Phase 5 task 3, partial)

`dialogue <Name>:` declares a sequenced block of statements. Calling `<Name>()` runs the body to completion. Inside a dialogue body, three statement forms are recognised (in addition to all normal statements):

```
dialogue MeetMerchant:
    say "A traveler approaches."           # bare narration
    say merchant: "Looking to trade?"      # actor-prefixed line
    choice:
        "Yes, show me your wares.":
            merchant.open_shop()
        "Just browsing.":
            ...
```

- `say <text-expr>` — prints the text to the runtime out buffer with a trailing newline.
- `say <actor-expr>: <text-expr>` — prints `Actor: text`. The actor expression's display: an `Instance` shows its class name (Wren-style); a string shows itself; anything else falls back to `display`.
- `choice:` — an indented list of `<label>:` branches. The runtime prints each label (numbered `[1]`, `[2]`, …) and runs the **first** branch's body. Real interactive selection is a follow-on once the UI surface (input modality, prompt rendering) is designed.
- `wait` inside a dialogue body raises a runtime error in v0.1 — per-dialogue suspension needs a separate scheduler from the per-state-instance one, planned for a Phase 5 follow-on.

Dialogue runs on the tree-walker, Twe's only runtime (the bytecode VM, which rejected this surface, was removed in web3d-M1).

### 4.11 Tilemaps

A `tilemap` block declares a tile-based map. The runtime handles rendering and collision based on tile traits (`solid`, `walkable`, `slow`, `trigger`).

### 4.12 Save schemas

A `save` block declares a versioned schema. `save_to(path, as: SaveSlot)` serializes; `load_from(path, as: SaveSlot)` deserializes and runs migrations.

### 4.13 Order of evaluation

For expressions: left-to-right.
For declarations at the top level: top-to-bottom.
For event handlers: by registration order, but the language makes no guarantee about determinism between handlers of the same event. **Don't depend on registration order between unrelated handlers.**

---

## 5. Type system reference

Twe v0.1 ships with non-strict mode only. See `02-type-system.md` for the full philosophy and the staged plan for strict and verified modes.

### 5.1 Inference rules

Types are inferred at:

- Variable declaration sites without annotations.
- Function returns without an explicit return type.
- Field initializers in declarative blocks.

The inference algorithm is Hindley-Milner with extensions for structural records, tagged unions, and dimensional units.

### 5.2 Subtyping

Twe has nominal subtyping for declarative blocks (an `entity Hero extends Sprite` is a subtype of `Sprite`) and structural subtyping for record types.

### 5.3 Optional types

`T?` means "either a `T` or `nil`." Indexing or member access on an optional requires explicit unwrap (`?.`, `if let`, or `match`).

```twe
let maybe_hero: Hero? = scene.find("hero")
if let hero = maybe_hero:
    hero.move(10, 0)
```

### 5.4 Union types

`A | B` is a tagged union. Match arms must exhaust the cases.

### 5.5 Dimensional checking

Operations on unit-typed values must be dimensionally compatible:

- `5m + 3m` is `8m`. Legal.
- `5m + 3s` is a type error (`+` / `-` need matching units).
- `5m / 1s` is `5 m/s`. Legal; the result type is the compound unit.
- `5m * 3s` is `m*s`; `5m * 3` is `15m`. Legal; `*` / `/` combine units, scalars are unit-less.

Conversion between compatible units is automatic at the type level (`30cm + 1m == 1.3m`).

**Enforcement (2026-06-01):** the `+` / `-` incompatible-unit check is enforced in **strict mode** / `twec verify` — `5m + 3s` reports `dimensional mismatch — cannot add \`m\` and \`s\``. Per the gradual-typing tiers, the default non-strict tier stays silent (no false positives); strict opts in to the check. (Unit *conversion* across compatible scales — `30cm + 1m` — is not yet performed; mismatched-unit *names* are what's checked.)

---

## 6. Built-in types

| Type | Description | Literal example |
|------|-------------|-----------------|
| `int` | 64-bit signed integer | `42`, `0xFF` |
| `float` | 64-bit IEEE 754 | `3.14`, `1e-3` |
| `bool` | `true` or `false` | `true` |
| `string` | UTF-8 string | `"hello"` |
| `nil` | The single nil value | `nil` |
| `vector` | 2D or 3D vector of float | `(1, 2)`, `(0, 1, 0)` |
| `color` | RGBA color, components `0..1` float | `color.red`, `color(1, 0, 0)` |
| `range of T` | Numeric range | `10..15`, `0..<count` |
| `percent` | Percentage | `5%` |
| `duration` | Time | `0.5s`, `200ms` |
| `length` | Distance | `5m`, `100px` |
| `mass` | Mass | `3kg` |
| `angle` | Angle | `90deg`, `pi rad` |
| `velocity` | Length over time | `5 m/s` |
| `array of T` / `T[]` | Dynamic 0-indexed array | `[1, 2, 3]` |
| `map of K => V` | Hash map | `{ "a": 1, "b": 2 }` |
| `set of T` | Hash set | `set[1, 2, 3]` |
| `T?` | Optional T | (no literal; produced by computation) |
| `A \| B` | Tagged union | (no literal; produced by computation) |

**Lists** have exactly these members: the field `.length`, and the methods `.append(x)`, `.prepend(x)`, `.pop_back()`, `.pop_front()`, `.contains(x)` and `.set(i, x)`; `x in list` tests membership. Any other member is an error. `twec verify` reports it where the value is known to be a list (web3d-M5); before, `.len()` passed verify and failed when it ran.

**Strings** have the field `.length`, the number of characters *(Lanternfall G0; before, strings had no length at all)*.

### 6.1 List comprehensions  *(Snake NP3)*

An array can also be built with a comprehension — `[<element> for <var> in <iterable>]`, with an optional `if <condition>` filter:

```twe
let doubled = [x * 2 for x in 0..5]            # [0, 2, 4, 6, 8, 10]
let evens   = [x for x in 0..10 if x > 5]      # [6, 7, 8, 9, 10]
let names    = [e.name for e in entities.of(Slime)]
```

The iterable is a range, list, or tuple (the same set `for` loops accept). The loop variable is scoped to the comprehension — it does not leak into the surrounding scope, and shadows any outer binding of the same name for the duration. Filtering follows Twe's truthiness rule (only `false` is falsy). The loop variable may shadow an existing binding; it is restored afterwards.

---

## 7. Standard library reference

Every function below is available in `twec play` (the 2D runtime) unless marked **3D** or **visual**. Drawing primitives additionally require a render context (`on render():` block) — calling them outside render is a runtime error.

### 7.1 Core

```twe
print("hello {name}")        # interpolated string to stdout
assert(hp >= 0, "negative hp")  # panics with message when false
```

`print` accepts any value; interpolation `{expr}` converts to string automatically.

The `time` module exposes the simulation clock:

```twe
time.dt              # seconds since the last tick — equals time.physics_dt
                     #  inside `on update(dt)`. 0.0 before the first tick.
time.physics_dt      # constant 1/60s — the fixed-timestep simulation rate
time.set_scale(0.3)  # Lanternfall G6: slow motion — each tick advances the game (physics and scripts) by 0.3 × physics_dt; 1.0 is normal, up to 4
time.scale           # the current scale
                     #  the engine guarantees. Read at top level to size
                     #  velocity-per-step state independently of dt being 0.0
                     #  before any frame has run.
```

**Phase 29 session 1:** the play loop drives ticks at the fixed `time.physics_dt` rate using a Glenn Fiedler accumulator. On display refresh rates above 60 Hz, some renders skip a tick; below 60 Hz, some renders run two. Either way, `dt` inside `on update(dt)` is constant — required for replay determinism and lockstep multiplayer. Under `time.set_scale(s)` it is the constant `s × physics_dt`: ticks still come 60 times a second, each advancing the game less (or more). The scale is set by the script, so replays stay deterministic.

The `gc` module configures the tracing-GC budget and exposes observability:

```twe
gc.budget_ms(2.0)        # cap per-safepoint sweep work at 2ms (default 2ms).
                         #  Lower → smoother frame times, slower reclamation.
                         #  Pass a tiny number like 0.5 for tight pacing budgets.
gc.last_collect_ms()     # wall-clock cost of the last completed sweep cycle,
                         #  in ms. Aggregates across however many incremental
                         #  steps the cycle took.
gc.bytes_alive()         # live heap bytes since the last sweep cycle finished.
```

**Phase 29 session 2:** sweep is incremental. The play-loop safepoint runs the mark phase once per cycle, then sweeps up to `gc.budget_ms` worth of objects per call; the cursor persists across frames so a large heap is collected over multiple safepoints rather than stalling one. Allocations during an in-flight sweep are pre-marked so they survive the round. The mark phase itself is still stop-the-world; bounding mark requires tri-color which lands as a follow-on.

The `replay` module captures and replays input frame logs:

```twe
replay.record("session.log")   # start writing input ambients each frame
replay.play("session.log")     # start replaying — synthetic input
                               #  overrides real keyboard/mouse
replay.stop()                  # end recording or playback
replay.is_playing()            # bool — true while replaying
```

**Phase 29 session 4:** the play loop calls into the replay subsystem after `update_key_state` and before the fixed-step accumulator runs. Recording snapshots the `key`, `key_press`, `mouse`, `mouse_held`, and `mouse_press` ambients to a small text log; playback overrides those ambients from the log so the script sees identical input across runs. Format details and what's not recorded (gamepad, system time, RNG reseeding) live in the module-level docs.

### 7.2 Math

All functions are available as `math.<name>`. Inside `visual` blocks a GPU-safe subset works, with the same meaning (§4.9).

```twe
math.abs(-3)           # 3
math.sqrt(9.0)         # 3.0
math.floor(3.7)        # 3
math.ceil(3.1)         # 4
math.min(2, 5)         # 2
math.max(2, 5)         # 5
math.mod(-1, 4)        # 3 — Euclidean modulo. `%` is reserved for percent literals.
math.sin(math.pi)      # ~0
math.cos(0.0)          # 1.0
math.atan2(1.0, 0.0)   # ~1.5708 — the angle of direction (x, y) = (0, 1); `facing: math.atan2(dx, dz)` turns a look toward (dx, dz)
math.noise((x, y))     # deterministic 2D value noise, range [-1, 1]
math.smoothstep(0.0, 1.0, t)  # smooth 0→1 curve
math.mix(a, b, t)      # linear interpolation; works on numbers or same-shape tuples
math.clamp(v, lo, hi)  # clamp v to [lo, hi]
math.pi                # 3.14159…
```

**Quaternions** (`quat.*`, Phase 21; for a look's `rotation:`, §4.9a). A quat is an object holding `(x, y, z, w)`:

```twe
quat.identity()                          # no rotation
quat.from_axis_angle(vec3(0, 1, 0), a)   # `a` radians about an axis
quat.from_euler(pitch, yaw, roll)        # Lanternfall E3: radians; yaw about +Y (as `facing`), then pitch about the turned +X, then roll about the resulting +Z
quat.look_along(dir)                     # Lanternfall E3: turns +Z (a mesh's front) to point along `dir`, keeping +Y up
quat.mul(a, b)                           # Hamilton product a·b: rotates by b, then by a
quat.slerp(a, b, t)                      # shortest-path blend
quat.to_mat4(q)
```

### 7.3 Random

```twe
random.float()              # float in [0, 1)
random.int(0..<10)          # int in [0, 9]
random.in_circle(radius: 40.0)    # (x, y) tuple uniformly in a circle
random.choice(["a", "b", "c"])    # random element from a list
random.shuffle(deck)              # in-place Fisher-Yates; returns nil
random.seed(42)                   # re-seed the PRNG (testing / replays)
```

### 7.4 Color

Named constants: `color.red`, `color.green`, `color.blue`, `color.white`, `color.black`, `color.gray`, `color.yellow`, `color.cyan`, `color.magenta`, `color.orange`, `color.purple`.

```twe
color.from_hex("#ff8800")        # parse #rrggbb or #rrggbbaa
color.hsv(200.0, 0.8, 1.0)      # hue in degrees, saturation/value 0–1
color.lerp(color.red, color.blue, 0.5)        # perceptual blend
color.lerp_linear(color.red, color.blue, 0.5) # gamma-correct blend
color.to_linear(color.red)       # sRGB → linear
color.to_srgb(c)                 # linear → sRGB
```

Every one of these is a **colour** (§2.5.7): `color.red * 0.5` is still one, and adding it to a `vec3` is an error.

### 7.5 Drawing  *(render context required)*

**Finalized v1.0 primitive set.** This is the complete, closed list of
2D drawing primitives — the open question from the design notes is
resolved here. Each filled shape has an outline counterpart; that
symmetry (`rect`/`rect_outline`, `circle`/`circle_outline`) is the rule.

```twe
rect(at: (10, 20), size: (100, 50), color: color.red)
rect_outline(at: (10, 20), size: (100, 50), thickness: 2.0, color: color.white)
circle(at: (320, 240), radius: 30.0, color: color.blue)
circle_outline(at: (320, 240), radius: 30.0, thickness: 2.0, color: color.cyan)
line(from: (0, 0), to: (100, 100), width: 2.0, color: color.white)
text("Score: {score}", at: (10, 10), size: 24, color: color.white)
```

Sprites and fonts (assets must be loaded first — see §7.9):

```twe
sprite(handle, at: (x, y))
sprite(handle, at: (x, y), size: (w, h))   # scaled
sprite_frame(atlas, at: (x, y), frame: 3)  # atlas cell, native size
sprite_frame_at(atlas, at: (x, y), size: (w, h), frame: 3)
text_with_font("Hi", at: (x, y), size: 18, color: color.white, font: my_font)
```

**Deliberately excluded** (compose from the above; kept out to honor
Principle 2 "one obvious way" and avoid an open-ended shape zoo):

- `triangle` / `polygon` — no example needs them; a convex shape is a
  `line` fan, and sprite art covers irregular shapes. Re-opens only if a
  shipped example genuinely requires filled arbitrary polygons.
- `arc` / `ellipse` / `bezier` — niche; not required by any of the 50+
  examples. An ellipse is a scaled sprite; an arc is a short line strip.
- `pixel` — degenerate `rect` of size `(1, 1)`.

**Where drawing happens** *(web3d-M6)*. Drawing calls don't draw immediately. Each one adds a command to the frame's draw list, and the runtime draws the list in call order once the frame's render code has run. The frame order is:
1. the top-level `on render():`;
2. the active scene state's `on render():`;
3. each entity's `render()`;
4. the `light2d` overlay, then the `fx` overlay.

Later commands draw over earlier ones. A script sees no difference from drawing immediately. The list is what lets 2D games, and the HUD over a 3D game, share one renderer.

All drawing primitives must be called from inside an `on render():`
handler; calling one elsewhere is a runtime error that points you at
`render` (do state mutation in `every` / `on update(dt)`).

**In 3D** (`twec play3d`, `twec build --target web`), the drawing calls draw a **HUD** over the scene: `text` and `rect` since web3d-M3, and every other call in this section since web3d-M6.
- **Coordinates** are the same 640×480 canvas as the 2D runtime, scaled to the window.
- **`text`** positions `at` as the baseline, uses the bundled ProggyClean font unless given one (`text_with_font`), and accepts any value (non-strings display).
- **Pictures match 2D.** The kernel draws a shape, glyph or sprite exactly as the 2D runtime does; `tests/canvas_2d.rs` compares them against reference frames.
- **UI widgets and panels** (`button`, `label`, `slider`, `panel`, …) work in 3D too since web3d-M6. They hit-test against `mouse.*`, which is in canvas units in both runtimes.

### 7.6 Input

**Keyboard** — `key.*` is held (true while down); `key_press.*` is edge-triggered (true for one frame on press):

```twe
on update(dt):
    if key.w:          # held
        move_up()
    if key_press.space:   # one frame
        jump()
```

Dynamic name lookup (for rebindable controls):

```twe
if key_held(settings.get("keys.up")):   # string key name
    dy -= 1.0
if key_pressed(settings.get("keys.fire")):
    shoot()
```

**Mouse:**

```twe
let x = mouse.x
let y = mouse.y
if mouse_press.left:    # click this frame
    fire()
if mouse_held.left:     # held
    drag()
let scroll = mouse.wheel
```

`mouse.x` / `mouse.y` are in the canvas units that `text()` / `rect()` use, in 2D and (since web3d-M4) in 3D, whatever the window size, so hit-testing a HUD button is a plain rectangle check. In 2D the canvas is 640×480; in 3D it is 480 units tall and as wide as the window's aspect (`screen.size`, §7.8). `mouse.dx` / `mouse.dy` are raw pointer motion since the last tick.

**Gamepad:**

```twe
if gamepad.connected:
    let lx = gamepad_axis.lx   # [-1, 1]
    let ly = gamepad_axis.ly
    if gamepad.a:              # held
        jump()
    if gamepad_press.start:    # edge-triggered
        pause(true)
```

Available buttons: `a b x y lb rb lt rt start select dup ddown dleft dright`. Axes: `lx ly rx ry lt rt`.

*web3d-M4:* the gamepad works in `twec play3d` (gilrs) and in web builds (the browser Gamepad API, "standard" mapping; the browser reports a pad only after its first button press). Stick `ly` / `ry` are +y up everywhere. In the browser the mouse is read on the game's canvas: right-click and the wheel go to the game, not the page.

### 7.7 Entities

```twe
spawn Slime at (100.0, 200.0)          # creates a new instance
spawn bots.Bot at vec3(0, 0, 5)         # a class an imported module declares (§9.2)
let shot = spawn Bullet at muzzle       # Lanternfall G0: spawn is also a value — the new entity
shot.dir = aim_dir                      #   so its fields can be set right away
despawn slime                           # removes it (fields still valid this frame)

for s in entities.of(Slime):           # iterate live instances
    let d = s.pos.x - player_x

let count = entities.count(Slime)      # faster than iterating just to count
```

Death hooks fire whenever any instance of a class is despawned:

```twe
on Slime.death(s):
    spawn Spark at (s.pos.x, s.pos.y)
```

### 7.7b 3D post-processing  *(`twec play3d` and web builds)*

```twe
postfx.tonemap("aces")            # the curve: "aces" (default), "agx", "neutral", "none"
postfx.exposure(0.5)              # exposure compensation in stops (default 0)
postfx.auto_exposure(true)        # adapt to the scene's brightness (default off)
postfx.ao(1.0)                    # ambient occlusion strength, 0 (off, default); 1 is physical
postfx.ao_radius(0.5)             # how far occluders reach, in world units (default 0.5)
postfx.taa(true)                  # temporal anti-aliasing (default off)
postfx.vignette(0.4)              # radial darkening, 0 (off) to 1 (full)
postfx.vignette_color(color.purple) # tint instead of darken (default black)
postfx.bloom(0.6)                 # bloom intensity, 0 (off, default)
postfx.bloom_threshold(1.0)       # HDR brightness where bloom starts; 0 = everything glows a little
postfx.dof(8, 1.4)                # depth of field: focus distance, f-number; (0, 0) = off
postfx.motion_blur(0.5)           # camera motion blur, shutter as a fraction of a frame; 0 = off
postfx.lut("looks/warm.cube", 1)  # colour grading: a .cube 3D LUT and its strength; 0 = off
postfx.ssr(1.0)                   # screen-space reflections, 0 (off, default) to 1
postfx.frustum_cull(true)         # cull hidden objects on the GPU (default on)
```

**Culling** *(web3d-M7)*. With `postfx.frustum_cull(true)` and 4096 or more opaque objects in a frame, the GPU culls them in two phases:
- first it draws what was visible last frame, from the frame's depth builds a depth pyramid, then draws whatever else the pyramid shows is visible;
- objects outside the view and objects hidden behind others (a building, a wall, a hill) are never drawn, and the picture is identical with and without it;
- below 4096 objects everything is drawn directly, because the pyramid costs more than it saves on a small scene;
- *(web3d-M7 follow-up)* it culls only while it pays. Every 720 frames the renderer times 60 frames with it and 60 without, and keeps it only if its frames were at least 5% shorter. Where everything is on screen and nothing is hidden, splitting the frame costs more than it saves (18 ms a frame in Chrome on an integrated GPU for the M7 stress scene). Under a vsync cap both come out alike and it stays off.

Natively the renderer asks for the discrete GPU on machines with two; the environment variable `TWE_GPU_POWER=low` asks for the integrated one. In the browser, the browser chooses: Chrome on Windows ignores a page's WebGPU `powerPreference` and uses the integrated GPU unless Chrome is set to "High performance" in Windows' graphics settings.

`TWE_GPU_PROFILE=1` (native) prints each frame pass's GPU time, averaged over 60 frames, to stderr: a diagnostic that stalls on the GPU every frame.

The HDR pipeline always runs. The steps from scene light to the display, in order *(web3d-M7)*:

- **Depth of field** simulates a real lens: a thin lens focused `focus` world units away at aperture f/`f_stop`. The focal length comes from the camera's field of view on a full-frame (24 mm tall) sensor.
  - Blur grows with distance from the focus plane, as a photograph's does. Blurry foreground spreads over sharp background, and a sharp object keeps its edges against a blurred background.
  - The blur is capped at 1.5% of the frame height.
  - A wide game camera has a short focal length, so realistic f-numbers (f/1.4 and up) blur little. Use f-numbers below 1 for a stylised shallow focus.
- **Motion blur** streaks the image along the camera's motion during the frame. `0.5` is a film camera's 180° shutter. Moving edges streak over a still background, as in a real exposure.
  - The streak is capped at 2.5% of the frame width.
  - Only camera motion blurs: objects that move on their own stay sharp (per-object motion vectors aren't implemented yet).

- **Exposure.** The frame is scaled by 2^`exposure`. With `auto_exposure(true)` it is also scaled so the scene's average brightness (a histogram of the frame, ignoring the darkest 40% and brightest 5% of pixels) lands on middle grey; the adaptation takes about a second, like an eye. `exposure` then shifts that result.
- **Bloom** (Jimenez 2014, as in Unreal, Unity HDRP and Blender Eevee). The bright parts of the frame are blurred through a chain of halving resolutions and summed, which gives glare a tight core and a wide, soft falloff, then added before the curve. Light above `bloom_threshold` blooms, with a soft knee; `bloom_threshold(0)` makes every surface glow slightly, as a real lens does.
- **The curve** (`postfx.tonemap`):
  - `"aces"`, the default, is ACES Filmic: the fitted RRT + ODT that Three.js and the glTF references use.
  - `"agx"` is AgX, Blender 4's default. Very bright colours fade toward white instead of shifting hue.
  - `"neutral"` is Khronos PBR Neutral. Colours below about 0.8 pass through almost unchanged, so product and material colours stay true.
  - `"none"` is a straight clamp.

  `postfx.tonemap(true)` / `(false)` still mean ACES / none. An unknown name is an error listing the valid ones.
- **Colour grading** (`postfx.lut`) passes the displayed colour through a 3D look-up table in the `.cube` format that DaVinci Resolve, Photoshop and most grading tools export. It is applied in display (sRGB) space, as those tools author it. Only 3D LUTs over the default 0–1 domain load; any other file is reported with the reason. `strength` blends the ungraded and graded images.
- **Vignette** last.

**Ambient occlusion** *(web3d-M7)*. `postfx.ao(1.0)` darkens light from the environment (IBL or `light.ambient`) where surfaces are hemmed in: corners, contact with the ground, the inside of a helmet. It is ground-truth ambient occlusion (GTAO):
- It measures, from the camera's depth, how much of the sky each point can see within `ao_radius`, so a flat floor stays unoccluded.
- It only affects indirect light. The sun and point lights have their own shadows (§7.7c).
- On bright surfaces, light bouncing between occluders softens it.
- It costs an extra depth-only pass over the scene. Alpha-masked glTF materials (leaves, fences) are cut out in that pass too.
- It is computed and blurred at half resolution *(web3d-M7 session 16)*: occlusion is soft, and at full resolution it cost `survive3d` about 18 ms a frame on an integrated GPU in Chrome.

**Anti-aliasing** *(web3d-M7)*. The scene always renders with 4× MSAA, which smooths geometric edges. `postfx.taa(true)` adds temporal anti-aliasing on top, which also smooths shading detail (specular sparkle, thin highlights):
- each frame is rendered with a sub-pixel jitter and blended into a history of earlier frames;
- the history is reprojected with the camera's motion and clamped to the new frame's neighbourhood, so moving the camera doesn't leave ghosts;
- objects that move on their own are kept sharp by the clamp, but can look slightly soft in fast motion (per-object motion vectors aren't implemented yet).

TAA is off by default, because it trades a little sharpness for stability. Shadows are covered in §7.7c.

**Screen-space reflections** *(web3d-M7)*. `postfx.ssr(strength)` makes glossy surfaces reflect the scene, not only the environment:
- **How.** Each glossy pixel follows its reflected ray through the depth buffer. Where the ray meets something on screen, the pixel reflects that instead of the environment (IBL, or the ambient colour), by `strength` × how much the surface reflects.
- **Which surfaces.** Only surfaces smooth enough to show it: roughness below 0.7, fading out from 0.35. Faint reflections (below 5%, e.g. a matte dielectric seen head-on) are skipped. Script-drawn primitives (roughness 0.5, a dielectric) barely reflect; glTF metals and polished floors do.
- **Screen-space limits.** Only what is on screen can be reflected: rays leaving the screen, passing behind something or turning back toward the camera fade to the environment. Rough reflections aren't blurred (they fade instead).
- **Cost.** The main pass writes a second target (the surface's normal, roughness and reflectance) only on frames with reflections on.

**Quality tiers** *(low-end track, 2026-10-14)*. A tier is the GPU budget a game runs under. The effects above are *requests*; the tier decides which of them the GPU can afford and drops the rest silently. Dropping an effect is a budget decision, not an error, so `twec verify` doesn't report it.

```twe
graphics.quality("medium")      # "auto" (default) | "low" | "medium" | "high" | "ultra"
graphics.render_scale(0.8)      # render the 3D scene at 80 % of the window per axis (0.25 – 1.0)
print(graphics.tier())          # the tier in effect: "medium"
```

**`"auto"` (the default when a game runs in a window or a browser tab).** A governor picks the budget, following the frame rate. It starts from the GPU's kind:
- discrete GPUs start on `ultra`;
- integrated or unknown GPUs on `high` (browsers don't report the kind);
- software rasterisers on `low`.

How it moves:
- **Down, fast.** When the frame interval stays above 1.2× the 60 fps target (or the monitor's refresh, if lower) for half a second, or above 1.08× for two seconds (the judder of a GPU that only just misses), it lowers the render scale by 0.1. Below 80 % of the tier's own scale it steps down a tier instead (on `low`, the scale may fall to 50 %): a cheaper tier at a sharp resolution looks better than a dearer one blurred, and every change stutters while the GPU's targets reallocate.
- **Up, slowly.** After three seconds on target, it probes back up 0.05. It never probes within ten seconds of a step down, and never above the tier it started on. It retries a higher tier only after a hold (10 s at first) that doubles each time that tier fails again, so a scene that only just fits doesn't bounce between tiers.
- **What it ignores.** Hitches over a quarter of a second, such as a tab switch or an asset load.

Tests, benchmarks, `?capture` and headless renders don't run the governor and render on `ultra`. Any explicit choice switches the governor off: `graphics.quality(tier)`, `graphics.render_scale`, or `TWE_QUALITY`. The browser console logs each change as `twe: quality <tier> at <n>% scale`; natively, `TWE_QUALITY_LOG=1` prints them.

| Tier | Scene scale | Particles | Shadowed point lights | Dropped effects |
|---|---:|---:|---:|---|
| `ultra` | 100 % | all | 4 | none |
| `high` | 100 % | all | 4 | volumetric fog (falls back to closed-form fog) |
| `medium` | 85 % | ½ | 2 | SSR, volumetric fog, TAA, motion blur; AO at quarter resolution; sun shadows hard-edged (4 taps, not PCSS) |
| `low` | 70 % | ¼ | 0 | AO, SSR, volumetric fog, TAA, depth of field, motion blur; sun shadows hard-edged |

How the tiers behave:
- **A tier never adds effects.** `high` doesn't turn bloom on; it only allows it.
- **`ultra` is the renderer as it was before tiers existed.** It is what tests, benchmarks and captures render on; a live game without a choice runs on `"auto"` (above).
- **Scene scale.** The 3D scene renders below the window's size, and the tonemap pass scales it up with bilinear filtering. The 2D HUD always draws at the window's own resolution, so text stays sharp.
- **`graphics.render_scale`** overrides the tier's scale and keeps everything else about the tier.
- **Particles are thinned per emission,** never to zero. They are cosmetic, so thinning them doesn't change a replay.
- **Native builds** also read `TWE_QUALITY=low|medium|high|ultra` for games that don't choose a tier.

Measured on an Intel UHD integrated GPU at 1280×720, GPU time per frame:

| Scene | `ultra` | `medium` | `low` |
|---|---:|---:|---:|
| `examples/stress_3d.twe` | 47 ms | 38 ms | 27 ms |
| `survive3d` | 8.4 ms | 6.5 ms | 3.4 ms |

Design and measurements: `docs/changes/2026-10-14-web3d-quality-tiers.md`.

### 7.7c 3D lights and shadows  *(`twec play3d` and web builds)*

```twe
light.ambient((0.05, 0.05, 0.05, 1.0))    # flat fill light
sun.direction(vec3(0.5, 1.0, 0.2))        # toward the sun
sun.intensity(1.0)
sun.shadow(true)                          # soft cascaded sun shadows
sun.shadow_extent(10.0)                   # metres; see below
let torch = light.add((2, 2, 0), color.orange, 8.0)   # at, color, radius -> handle
light.set(torch, (2, 2.2, 0), color.orange, 8.0)      # move / recolour
light.set_radius(torch, 9.0)
light.shadow(torch, true)                 # this light casts shadows
light.cone(torch, vec3(0, -1, 0), 30)     # a spot light: direction, half-angle in degrees (180 = point again)
light.remove(torch)
light.clear()                             # remove every point light
light.fog(0.05, 0.3, (0.7, 0.75, 0.8))    # height fog: density, falloff, colour; density 0 = off
light.background((0.02, 0.03, 0.08))      # Lanternfall E6: the colour behind the scene (a night sky); plain fog fades toward it
light.volumetric(true)                    # light the fog per point: shafts, halos
light.environment("assets/sky.hdr", 1.0)  # image-based lighting from an HDR sky; intensity 0 = off
```

- **Image-based lighting** *(web3d-M7 session 16)*. `light.environment(path, intensity)` lights the scene from an equirectangular Radiance `.hdr` image:
  - diffuse light from every direction (spherical-harmonic irradiance);
  - reflections in glossy and metal surfaces (a prefiltered specular map with the split-sum DFG table), which `postfx.ssr` replaces where it finds the scene;
  - it takes the place of `light.ambient`'s flat colour; the sun and point lights still add, and it casts no shadows;
  - the background stays the plain background colour.

  The image can be computed rather than downloaded: `survive3d`'s dusk sky is written by `tests/gen_survive3d_sky.rs`. A path that isn't a `.hdr`, or a negative intensity, is an error.

- **Up to 1024 point and spot lights** *(web3d-M7)*. `light.add` errors past that. Shading is clustered: the view is divided into a 32 × 18 × 64 grid (depth slices growing exponentially), each cluster lists the lights that reach it, and a surface shades only its cluster's lights. *(16 × 9 × 24 until the M7 follow-up: seen from a distance, each of those clusters spanned so much ground that it listed dozens of lights.)* A scene can hold hundreds of lights while each pixel pays for the few near it. (Before web3d-M7 there were 8.)
- `light.cone(h, direction, angle)` turns a light into a spot light shining along `direction`, lighting `angle` degrees either side of it. The edge fades over the outer fifth of the angle. An angle of 180 or more makes it a point light again.
- `light.shadow(h, true)` makes a light cast shadows (web3d-M7). At most 4 lights have shadows in a frame, each a 512² cube map. When more ask, the 4 nearest the camera get them and the others light without shadows, so the budget follows the player. A new or removed light starts without shadows.
- **Sun shadows** *(web3d-M7)* use three cascades fitted to the camera's view:
  - they reach `4 × sun.shadow_extent` metres from the camera;
  - casters up to `sun.shadow_extent` outside the view still cast into it;
  - they are snapped to whole texels, so edges don't shimmer as the camera moves.
- Sun shadows are soft (PCSS): sharp where an object meets the ground, softer the further the shadow falls from its caster. The sun's apparent size is fixed.
- The environment map (§7.7b's IBL) casts no shadows.

**Height fog** *(web3d-M7)*. `light.fog(density, falloff, color)` fills the air with fog that is thickest at ground level (y = 0) and thins with height:
- the density at height y is `density · e^(-falloff · y)` per world unit; `falloff` 0 gives the same density everywhere;
- how much fog a pixel shows is the fog along the whole line of sight, computed exactly, so looking up out of a valley clears and looking across it doesn't;
- the fog is its `color`, glowing brighter looking toward the sun;
- it covers every surface, translucent ones included, and the background;
- `light.fog(0, 0, color.white)` turns it off.

**Volumetric fog** *(web3d-M7)*. `light.volumetric(true)` lights that fog point by point instead of with the closed-form integral:
- **Light shafts.** Where the sun's shadow falls (with `sun.shadow(true)`), the fog loses its sunlight, so light shafts slant between the shadow casters. A quarter of the fog's light is sky light, which no shadow blocks.
- **Halos.** Point and spot lights light the fog around them.
- **Where no shadow falls,** it looks like the closed-form fog.
- **How.** The view is divided into 160 × 90 × 64 froxels (depth slices growing exponentially to the far plane); a compute pass lights each froxel, a second integrates them front to back, and each pixel takes the fog in front of it.
- **Limits.** Point-light shadows don't cut the fog. Translucent surfaces are fogged as the opaque surface behind them. The slices are visible as soft banding at sharp shadow edges.

**Translucency** *(web3d-M7)*. A draw colour with alpha below 1 (`cube(at: p, color: (0.2, 0.6, 1.0, 0.4))`) draws translucent, and so do glTF materials with `alphaMode: BLEND`:
- translucent surfaces are drawn after everything opaque, sorted back to front by distance (each glTF primitive by its own centre), and blended over what is behind them;
- double-sided glTF materials draw their back faces first, so the inside of a glass shows through its front;
- translucent draws cast no shadows and don't occlude ambient light (glTF BLEND primitives of opaque meshes still cast shadows);
- a draw with a `visual` material stays opaque whatever its alpha;
- surfaces that cross each other can blend in the wrong order where they overlap: sorting is per surface, not per pixel.

### 7.8 Camera

**2D** (`twec play`):

```twe
camera.pos = (player_x, player_y)  # world-coord at screen center
camera.zoom = 1.5                  # >1 zooms in
camera.follow((player_x, player_y), 0.1)  # exponential smooth
camera.shake(8.0, 0.3)            # amplitude px, duration s
camera.reset()                    # snap to defaults
```

**3D** (`twec play3d`): `camera.eye`, `camera.target`, `camera.up` are 3-tuples. `camera.far` *(web3d-M7 session 16)* is the view distance in metres, default 100: nothing further from the camera is drawn. Raise it for large scenes (`camera.far = 1200.0` shows a 600 m field from 400 m away).

**World ↔ screen** *(Lanternfall E1)*. `camera.fov` is the vertical field of view in degrees (default 60, clamped to 5–170). Three methods map between the world and the HUD canvas, using the same view and projection the renderer draws with (`src/camera3d.rs`), at the aspect of the window the game is shown in:

```twe
# Where a world point is on the HUD: (x, y), or nil when it is behind the camera.
# Points off the side of the view still project (outside the canvas), so a
# script can clamp them to an edge arrow.
let tag = camera.project(bot.pos + vec3(0, 2.2, 0))
if tag != nil:
    text(bot.name, (tag.x - 30, tag.y), 14, color.white)

# Where the cursor points on a horizontal plane (a vec3), or nil when the ray
# never meets it in front of the camera — top-down aiming.
let aim = camera.ground_point(mouse.pos, 1.0)

# The ray itself: an object with `origin` and unit `dir` (vec3s).
let r = camera.ray(mouse.pos)
let hit = physics.raycast(r.origin, r.dir, 200.0)
```

**The 3D HUD keeps its proportions.** In a 3D game the HUD canvas is 480 units tall and as wide as the window's aspect makes it: 640×480 at 4:3 (the same as 2D), about 853×480 at 16:9. `screen.size` and `screen.center` report it, `screen.aspect` is the window's width over height, and `mouse.x` / `mouse.y` are measured in it — so text, circles and a round minimap don't stretch, and right-aligned HUD items should position from `screen.size.x`, not 640. The window size is input: the 3D shells report it every tick, and replay logs (`TWE-REPLAY v3`) carry it, so a recorded run projects the same way when replayed.

The `camera2d.*` namespace (v1.0.1 Session 8) adds **follow with deadzone**, **animated zoom**, **cinematic pan**, and **world bounds clamp** — the four Survivors/platformer/RPG camera patterns scripts were re-implementing by hand:

```twe
# Follow the player; camera only moves when the player drifts outside
# the 60×40 deadzone box centered on the camera. lerp = blend toward
# the deadzone edge (0 = no movement, 1 = snap).
camera2d.follow(target: (player.x, player.y), lerp: 0.15, deadzone: (60, 40))

# Eased zoom from current value to 1.4 over 0.6 seconds. Calling
# again before the previous finishes retargets from the current
# interpolated value — no snap.
camera2d.zoom_to(value: 1.4, duration: 0.6)

# Scripted pan A → B over 1.5 seconds. Uses ease_in_out_cubic.
camera2d.cinematic_pan(from: arena_center, to: boss_pos, duration: 1.5)

# Clamp `camera.pos` to a world-bounds rect — set once at level load.
camera2d.bounds(x: 0, y: 0, w: 4096, h: 2048)
camera2d.clear_bounds()
```

Animations live in a thread-local; the play loop calls `camera2d_tick(env, frame_dt)` between camera-shake decay and the camera transform read. `zoom_to(value, 0)` is the snap path (no animation). Bounds clamp every frame in `camera2d_tick`, after pan animations apply.

### 7.8b VFX  *(v1.0.1 Session 1)*

The `fx.*` namespace is a procedural visual-effects library. Every effect is generated from code — no PNG assets, no shaders, no cloud lookups. State lives on the runtime side; scripts fire and forget.

```twe
fx.hit_flash(at: enemy.pos, size: (28, 28),
             color: (1.0, 1.0, 1.0, 0.8), duration: 0.08)
fx.screen_shake(amount: 8.0, duration: 0.25)
fx.hit_stop(duration: 0.05)                # freeze gameplay for N seconds
fx.damage_number(at: pos, value: 42, color: color.red)
fx.crit_text(at: pos, value: 100)          # bigger, yellow, longer-lived
fx.death_burst(at: pos, count: 12, color: color.cyan)
fx.pickup_pop(at: pos, color: color.yellow)
fx.dash_trail(at: entity.pos, color: color.white)  # call per-frame for a streak
fx.level_up_ring(at: pos, color: color.yellow)
fx.blood_splat(at: pos, dir: (fx_dir, fy_dir), color: color.red)
fx.muzzle_flash(at: pos, dir: (fx_dir, fy_dir))
fx.ground_shockwave(at: pos, radius: 60.0)
```

Determinism contract:
- **Visual fx** (everything except `hit_stop` and `screen_shake`) decay on wall-clock `frame_dt` since they are render-only and never observed by scripts. Replay of the same input may render minor per-frame variations in their appearance but gameplay state is unchanged.
- **`fx.hit_stop(duration)`** counts in physics ticks: `ceil(duration / time.physics_dt)`. Each scheduled tick is consumed inside the play loop's substep accumulator before `tick_frame` runs; the substep is skipped (`accumulator` still drains, so wall-clock doesn't accumulate a backlog). Replay sees the same number of skipped substeps regardless of host FPS.
- **`fx.screen_shake(amount, duration)`** delegates to the same internal state as the older `camera.shake(...)`. `fx.screen_shake` is the new canonical surface (P2: one obvious way); `camera.shake` remains for backwards compatibility. Stacking semantics: max amplitude wins, max remaining duration wins. *(Lanternfall E2)* The shake's noise has its own stream: it no longer draws from `random.*`, which made a shaking game's random numbers depend on the display's frame rate.

**In 3D games** *(Lanternfall E2)*:
- **The same calls work,** with the same meanings.
- **Positions.** Give an effect a `vec3` position and it is anchored to that world point: drawn on the HUD where the point projects each frame (and hidden while it is behind the camera), so a damage number stays over the enemy it was dealt to as the camera moves. A 2-tuple position is a HUD point, as in 2D.
  ```twe
  fx.damage_number(enemy.pos + vec3(0, 2, 0), 42, color.red)
  ```
- **Shake.** `fx.screen_shake` moves the camera along its right and up axes, scaled so `amount` is in HUD units at the target's distance. `camera.project` includes the frame's shake, since it is for drawing; `camera.ray` / `camera.ground_point` don't, so aim stays steady.
- **Hit-stop.** `fx.hit_stop` freezes whole simulation ticks: no physics, no script, and no input taken (presses wait for the next real tick).
- **Pause.** Physics also holds still while the game is paused, unless a persistent state keeps the world running.
- **`fx.hit_flash`** draws a 2D rectangle. For a 3D model's flash, use the look's `glow:` (§4.9a).

Reference example: `examples/fx_demo.twe`.

### 7.8c Tween *(v1.0.1 Session 2)*

The `tween.*` namespace ships **six pure functions** for deterministic easing. No thread-local state, no `dt` accumulator — outputs are byte-identical functions of inputs, so easing math participates in the Phase 29 replay contract for free.

```twe
tween.ease(name, t)                        # Penner curve at t ∈ [0, 1]
tween.lerp(a, b, t)                        # linear interp
tween.lerp_eased(a, b, t, ease_name)       # lerp(a, b, ease(name, t))
tween.bounce(a, b, t)                      # out-and-back: a → b → a, peaks at t=0.5
tween.shake(seed, t, freq)                 # decaying sinusoid in [-1, 1]·(1-t)
tween.eases()                              # list of supported ease names
```

`t` is clamped to `[0, 1]` inside `ease` / `lerp` / `lerp_eased` / `bounce` — callers don't have to worry about overshoot from a slightly-off accumulator.

Supported ease names (Penner family + WGSL `smoothstep` alias):

```
linear
ease_in_quad      ease_out_quad      ease_in_out_quad
ease_in_cubic     ease_out_cubic     ease_in_out_cubic
ease_in_quart     ease_out_quart     ease_in_out_quart
ease_out_back     ease_out_elastic   ease_out_bounce
smoothstep        # alias for ease_in_out_quad — same 3t² − 2t³ Hermite
```

Why pure functions and not a stateful registry: Twe has no refs, and a registry would couple the easing layer to a tick source that re-introduces the determinism worry the language design specifically wants to eliminate. Scripts can build a registry on top in a handful of lines — the language ships the deterministic primitive.

Usage (a damage-number lift over half a second):

```twe
entity DamageNumber:
    var spawn_t: float = 0.0

on update(dn):
    let age = time.now - dn.spawn_t
    if age >= 0.5:
        dn.kill()
        return
    let t = age / 0.5
    dn.y = dn.spawn_y - tween.ease("ease_out_cubic", t) * 40.0
    dn.alpha = 1.0 - tween.ease("linear", t)
```

A UI-bounce on a score widget:

```twe
let bumped_scale = tween.bounce(1.0, 1.15, ui_bump_t)   # ui_bump_t advances 0→1
```

A deterministic shake offset (e.g. on a level-up flash):

```twe
let dx = tween.shake(seed: 17, t: shake_t, freq: 8.0) * 4.0
```

Reference test: `tests/programs/tween.twe`.

### 7.8d 2D dynamic lighting *(v1.0.1 Session 3)*

The `light2d.*` namespace draws an ambient darkness overlay plus per-frame glow circles over the rendered world. Scripts call `light2d.add(...)` once per light each frame inside `on render():` — same fire-and-forget shape as `rect(...)` / `circle(...)` / `fx.*`. Lights clear at end-of-frame; ambient and occluder lists persist.

```twe
on render():
    # ...world render here...
    light2d.ambient(color.rgba(0.02, 0.04, 0.10, 0.78))   # dark blue
    light2d.add(at: torch_pos, color: color.warm_orange,
                radius: 120, flicker: 0.18)
    light2d.add(at: (player.x, player.y), color: color.white,
                radius: 90, flicker: 0.0)
    # Optional occluder registration (shadow math is a v1.0.2 follow-on).
    light2d.cast_shadows(tilemap_solid_aabbs(map))
```

Up to 16 lights per frame; further calls drop silently and increment a counter the engine HUD can expose. Lights are rendered as soft alpha-blended halos in 6 concentric rings (centre fully tinted, outer ring fully transparent). The ambient pass dims the world; lights brighten lit spots.

**Determinism contract:** `light2d.*` calls return NIL — the script can't read the light buffer back. Flicker is driven by wall-clock seconds, same regime as the visual fx layer; replay parity is preserved by construction. Per-pixel shadow occlusion against the registered `cast_shadows` AABBs is the v1.0.2 follow-on, ideally implemented as a custom WGSL fragment-shader pass (true additive blending in the same pass). The MVP uses the kernel canvas's alpha blending; the visual effect is "dim dungeon + warm torch halos," not photoreal additive lighting.

Reference example: `examples/dungeon_demo.twe`.

### 7.9 Assets

```twe
let img   = load("assets/hero.png")
let atlas = load_atlas("assets/walk.png", (4, 1))  # (cols, rows)
let font  = load_font("assets/pixel.ttf")
let sfx   = sound.load("assets/hit.wav")
```

All loads are eager path-checked, lazy decoded. Errors on missing files fail fast.

### 7.9b Tilemaps

```twe
# Build a tilemap from a string layout. Each character is one tile.
let map = tilemap(
    layout: "...\n###\n...",
    tile_size: 32,
    tiles: [
        (".", "sky", []),
        ("#", "wall", ["solid"]),
    ]
)

tilemap_render(map, at: (0, 0))                     # blit
tilemap_at(map, x, y)                               # tile name at pixel (x, y), or ""
tilemap_solid_at(map, x, y)                         # tile carries the `solid` trait
tilemap_solid_aabb(map, x, y, w, h)                 # any corner of the AABB is solid
tilemap_aabb_touches(map, x, y, w, h, "spike")      # any corner of the AABB is named
```

The `_aabb` helpers sample all four corners of the box; they fit the platformer "is the player AABB clipping a tile?" pattern without a userland 4-corner loop. They do not sweep — at very high velocity an AABB can tunnel through a 1-tile-thick wall in a single frame, so cap fall speed accordingly. (A future swept primitive is on the roadmap.)

### 7.10 Audio

**Where sound plays (web3d-M4):**
- **Native shells (`twec play` / `play3d`):** quad-snd; **browser:** WebAudio. 2D draw builtins queue sound through `audio_host`, the shell plays it (web3d-M6).
- **Native 3D shell** (`twec play3d`): `quad-snd`.
- **Browser** (`twec build --target web`): WebAudio. The first key press or click unlocks it, because browsers block sound until the player interacts.

Pools, ducking and scheduling behave the same in all three. Paths are relative to the game's folder; in a web build they come from its `game.twebundle`.

```twe
let sfx = sound.load("hit.wav")
sound.play(sfx)                     # play once
sound.play_at(sfx, 0.5)             # play once at volume 0–1
sound.play3d(sfx, at, 30.0)         # play once, quieter with distance from the camera
sound.set_volume(sfx, 0.5)          # set the volume of what is playing
sound.stop(sfx)                     # stop every instance (one-shots and music)

let theme = sound.load("theme.ogg")
music.play(theme)                   # looped (music.play_at(theme, v) for a volume)
music.is_playing(theme)             # true until music.stop / sound.stop (2026-11-04)
music.stop(theme)

# Phase 29 session 5: tick-accurate scheduling for rhythm games.
sound.now()                         # simulation time in seconds
sound.schedule(sfx, when, vol)      # queue a one-shot for time `when`
sound.scheduled_count()             # how many entries are queued
```

WAV and Ogg Vorbis supported.

`music.is_playing(handle)` is true from `music.play` / `music.play_at` (or a `music.layer` starting the track) until `music.stop` / `sound.stop` (or the end of a `music.crossfade` away from it). It comes from the simulation's own record, not the audio device, so it reads the same in every replay and with no audio at all (`twec run`, tests). There is no `sound.is_playing` for one-shots: that would need the audio device's clock, and game logic that depended on it would stop being deterministic. A hot reload stops the looped tracks, so the reloaded script starts in silence and `music.is_playing` stays true to what is heard.

`sound.now()` returns the simulation clock that `sound.schedule(...)` deadlines compare against. The clock advances by exactly `time.physics_dt` (1/60s) per fixed-step substep, so a sound queued for `t = sound.now() + 0.5` fires on the same tick across two runs of the same input — the foundation for rhythm-game determinism.

**Honest deferral:** the underlying audio backend (quad-snd) is buffer-aligned, not sample-aligned. Scheduled sounds fire on the simulation tick that crosses their deadline, giving ±1/60s ≈ ±16.7ms accuracy. True sample-accurate scheduling would require a different audio crate (cpal + custom mixer) — captured as a follow-on phase.

### 7.10b Audio polish *(v1.0.1 Session 4)*

Survivors-class audio without per-voice-handle support. Three families of builtin extend `sound.*` / `music.*`:

```twe
# 1) Pool throttling — a 9th overlapping play inside the 1.0s window is dropped.
sound.pool(hit_sfx, max_voices: 8)
sound.play(hit_sfx)        # cheap repeat; the pool drops over-budget calls

# 2) Ducking — pooled SFX in a named channel scale down while another sound is sounding.
sound.duck(channel: "sfx", to: 0.3, while_playing: "music/boss_intro.ogg")

# 3) Music layers — multiple looped tracks, weights ramp to targets at 4.0/s (~0.25s/0→1).
music.layer("music/base.ogg", weight: 1.0)
music.layer("music/drums.ogg", weight: enemy_count / 50.0)   # blends in as enemies arrive
music.crossfade("music/level1.ogg", "music/level2.ogg", duration: 2.0)
```

**How pool budgets are enforced.** The quad-snd audio backend is fire-and-forget — once a sound starts, no per-voice handle exists to steal voices from. The pool is therefore implemented as a **rolling time-window throttle**: each call to `sound.play(handle)` for a pooled path records a timestamp; calls exceeding `max_voices` within the 1.0s window are silently dropped. The user experience is "200 overlapping plays no longer overlap into clipping," which is the actual ask.

**Duck factor application.** Duck scales are applied to the volume passed to `play_sound` at call time. A duck is "active" if any of: a music layer with that path has `current_weight > 0`, *or* a pool in the same path has a recent play within the window. Mid-play volume changes are not retro-applied to already-started sounds (consequence of the fire-and-forget backend) — for music tracks this doesn't matter (`set_sound_volume` ramps work because layers are single-voice loops); for SFX one-shots the next play picks up the new factor.

**Crossfades** ramp via `set_sound_volume` on both endpoints — the `from` track stops when its volume hits zero. Multiple concurrent crossfades are allowed and tick independently.

**Honest deferral:** true per-voice voice-stealing + per-voice volume ramps need a different audio crate (`cpal` + custom mixer). Captured as a v1.0.2 follow-on; the v1.0.1 throttle + duck-at-call-time covers the Survivors-class case.

### 7.11 Save / load

```twe
save_to("save.json", { wave: wave_index, score: kills })
let data = load_from("save.json")
let wave = data.wave
```

`save_to` serializes any Twe value to JSON. `load_from` returns a record. Path is relative to the project directory at runtime; inside a built `.exe` the save file lands in the OS data directory.

### 7.11b Save schema migrations *(v1.0.1 Session 5)*

A real shipping game eventually patches its save format. `save.*` ships schema-version stamping so the script can migrate old saves forward on load.

```twe
# Declare the running game's schema at process start. Defaults to 1.
save.set_schema_version(3)

# Reading a save populates the typed store *and* records the version
# the file was written with. Saves written before this session carry
# no version key and load as v1 (the unstamped historical layout).
if save.try_read("save.json"):
    let v = save.loaded_version()
    if v < 2:
        # v1 → v2: clamp player level to at least 1 (an old bug let
        # it drop to 0 and crash the upgrade picker).
        let lvl = save.get_int("level")
        if lvl < 1:
            save.int("level", 1)
    if v < 3:
        # v2 → v3: rename a key from "char_class" to "class".
        if save.has("char_class"):
            save.string("class", save.get_string("char_class"))
            save.remove("char_class")

# `save.write` stamps the current schema version into the file.
save.write("save.json")
```

Reserved key: `_schema_version` is the stamping key inside the saved JSON. It does NOT leak through the user-visible typed getters (`save.has` returns `false` for it, `save.get_int` returns `nil`). Scripts read it only via `save.loaded_version()`.

**Honest deferral:** the canonical `save SaveSlot:` block with `migration from N:` sub-blocks (Example 7 / `docs/07-save-system.md`) is the long-form syntax — language-level keyword, AST node, parser block, both runtime mirrors. That's a phase-sized chunk on its own; v1.0.1 ships the call-and-go form (this section) and captures the block syntax as a v1.0.2 follow-on. The functional intent — "saves survive a patch" — ships now.

### 7.12 Settings (persistent config)

```twe
settings.set_default("keys.right", "right")   # only sets if absent
settings.try_load("game.save")                # silently ok if missing

settings.set("vol", 0.8)
let v = settings.get("vol")       # nil if not set
let ok = settings.has("vol")      # bool

settings.save("game.save")
settings.load("game.save")        # errors if missing — use try_load for optional
```

### 7.13 UI widgets  *(render context required)*

All widgets are immediate-mode: they draw AND hit-test in the same call.

```twe
if button(at: (160, 200), size: (320, 50), label: "Start"):
    -> playing

label(at: (10, 10), size: (200, 30), text: "Score: {score}")
progress_bar(at: (10, 40), size: (200, 16), value: hp / max_hp)

var vol = slider(at: (10, 80), size: (200, 20), value: vol, min: 0.0, max: 1.0)
var muted = checkbox(at: (10, 110), size: (20, 20), value: muted)
var lang_idx = dropdown(at: (10, 140), size: (200, 30), options: ["EN","FR","JP"], selected: lang_idx)
var name = text_input(at: (10, 180), size: (200, 30), value: name)
var binding = key_input(at: (10, 220), size: (200, 30), value: binding)
```

**Layout helpers** — return `{ at, size }` so you can pipe into widgets:

```twe
let slot = grid(at: (20, 100), size: (600, 400), cols: 3, rows: 2, index: i, gap: 8)
if button(at: slot.at, size: slot.size, label: items[i]):
    select(i)
```

Also: `stack(...)`, `flex(...)`, `panel(at:, size:)`, `scroll(at:, size:, content_height:)`.

#### 7.13b Nine-slice panels *(v1.0.1 Session 7)*

UI skins via a stretched nine-patch texture. Four corners are pinned at their texture-pixel size; four edges stretch along one axis; the center fills the inner rect.

```twe
# Build a reusable skin handle. Path + border-width in pixels.
let panel_skin = nine_slice("ui/panel.png", 12)

# Render anywhere — the skin handle is cached.
panel_skinned(at: (40, 60), size: (320, 80), skin: panel_skin)
panel_skinned(at: (40, 160), size: (480, 200), skin: panel_skin)
```

The texture is path-validated when `nine_slice(...)` is called (misspelled assets surface early) and lazily GL-decoded on the first paint inside `on render():` — same caching shape as `sprite(...)` / `load_atlas(...)`. Calls where `w < 2 * border` or `h < 2 * border` no-op rather than panic (the corners would overlap). Reuses [src/stdlib.rs](../src/stdlib.rs) `SPRITE_CACHE`.

### 7.14 Pause

```twe
pause(true)          # halts every-clocks + entity ticks; render stays live
pause(false)
let p = is_paused()

auto_pause_when_idle(30.0)   # pause after 30s with no input
auto_pause_on_blur(true)     # pause when window loses focus (Windows; macOS/Linux stubbed)
```

*web3d-M4:* in `twec play3d` focus comes from the window's focus events, and in a web build from the page (a hidden tab or an unfocused window counts as blurred), so `auto_pause_on_blur(true)` works on every 3D shell. A pause the game set itself is never lifted by focus returning.

#### 7.14a Quitting *(web3d-M0)*

```twe
quit_on_escape(false)   # the game handles Escape itself (e.g. opens a pause menu)
quit()                  # end the game after the current frame (a menu's Quit button)
```

By default Escape closes the game window — a prototyping convenience, identical in `twec play`, `twec play3d`, and shipped builds. A game that uses Escape (a pause menu) calls `quit_on_escape(false)` once at startup, and then must offer its own exit via `quit()`. Before web3d-M0 Escape was hard-wired, so a script's Escape handler never ran, and there was no way to quit from script. Headless runs (`twec run`) ignore `quit()`. Both reset to their defaults on hot reload.

#### 7.14b Per-state pause opt-out *(v1.0.1 Session 6)*

A state registered as **persistent** keeps ticking through the global pause flag — its `on update(dt):` body, every-clocks, predicate hooks, and key-press handlers all fire while the rest of the world is frozen. Pause menus, debug HUDs, and toast notifications use this to stay interactive under pause.

```twe
# Register at startup. The names match `state X:` block names.
persistent_state("pause_menu")
persistent_state("hud_overlay")

# Inspect or unregister:
is_persistent_state("pause_menu")    # true
clear_persistent_state("pause_menu") # remove one
clear_persistent_states()            # remove all
```

When the global pause is set, `eval::tick_frame` skips the top-level `on update()` plus any entity / scene whose current state is NOT persistent. The render path is unaffected; persistent states still see their `on render():` fire.

An entity is in its `initial:` state from the moment it is spawned (fixed in Lanternfall G7 — before, only scenes entered theirs, so an entity's persistent state never applied). So a menu that must keep working while the world is frozen is an entity whose initial state is persistent, with an `update` method:

```twe
entity Shell:
    initial: running
    state running:
        persistent
    function update(dt):
        if key_press.escape:
            pause(not is_paused())   # still runs while paused
```

**Honest scope reduction:** the plan's canonical surface is parser-sugar on the `state` block —

```twe
state pause_menu:
    pause: false           # never paused
state hud_overlay:
    persistent             # alias — never paused
```

— which requires a new keyword, an AST field, parser work, and codegen mirror in both runtimes. That's a phase-sized chunk. v1.0.1 ships the stdlib registry (above) to close the [CLAUDE.md](../CLAUDE.md) "What is open" item with the same functional semantic; the block-sugar form defers to v1.0.2.

### 7.15 Localization

```twe
lang.load("en", "assets/en.json")   # { "start": "Start Game", ... }
lang.load("fr", "assets/fr.json")
lang.set_locale("fr")

text(lang.t("start"), at: (200, 200), size: 24, color: color.white)
text(lang.tf("score", [kills]), at: (10, 10), size: 18, color: color.white)
```

`lang.t(key)` returns the key itself if the locale is missing the entry.

### 7.16 OS / clipboard / data directory

```twe
let text = os.clipboard.read()   # empty string if unavailable
os.clipboard.write("copied!")

# Per-user, writable directory for saves + settings. Created on first
# call, so a shipped .exe (whose bundle mounts read-only) has a safe
# place to write. Pass a single app-name folder (no path separators).
let dir = os.data_dir("MyGame")
#   Windows: %APPDATA%\MyGame   macOS: ~/Library/Application Support/MyGame
#   Linux:   $XDG_DATA_HOME/MyGame (or ~/.local/share/MyGame)
#   WASM:    "MyGame" — see below
#   TWE_DATA_DIR set: $TWE_DATA_DIR/MyGame (tests, portable installs)
save.write(dir + "/slot1.json")
settings.save(dir + "/settings.json")
```

*web3d-M4:* in a web build, `save.*` and `settings.*` read and write the page's `localStorage`. The path is the key (prefixed `twe:`), so the code above stores `twe:MyGame/slot1.json` and works unchanged in the browser. `save.try_read` / `settings.try_load` return `false` when the key is absent. If the page has no storage (some private modes), writes fail with a runtime error rather than silently losing the save.

### 7.17 Screenshot

```twe
screenshot("screenshot.png")   # saves current frame; also bound to F12 in twec play
```

*web3d-M6:* `twec play` saves the frame at the canvas's own 640×480, whatever the window size. Its window is resizable, and the canvas scales to fit with black bars (letterboxed). `TWE_CAPTURE=N:path` saves frame `N` with fixed timing and no input, then exits; the M6 reference frames are made this way.

### 7.18 Steam  *(optional — requires `--features steam` build)*

Available when the game is launched via Steam (Steam client running + `steam_appid.txt` present). All calls are no-ops in non-Steam builds or when Steam is not running.

```twe
achievement.unlock("FIRST_KILL")     # unlocks a Steam achievement by API name
stat.set("KILLS_TOTAL", kills)       # set an integer or float stat
stat.get("KILLS_TOTAL")              # returns the current value (0 if unset)
cloud.save("slot1.json", data_str)   # write to Steam Cloud (string payload)
cloud.load("slot1.json")             # returns string or nil if not found
```

Stats are committed to Steam servers automatically on clean exit. Call `stat.commit()` to flush mid-session.

### 7.19 Replay  *(v1.0.1 Session 10)*

```twe
replay.record("session.replay")       # capture keyboard + mouse to disk
replay.play("session.replay")          # replay a captured log into the live env
replay.stop()                          # end either mode
```

`replay.tick` runs once per simulation step inside the play loop, so user code doesn't observe the recorder. The deterministic-input contract from Phase 29 still holds: same script + same input log → byte-identical run.

**The input-command stream** *(web3d-M4)*. In the 3D shells (`twec play3d` and web builds) input reaches the simulation only as one *input command* per fixed tick: keys, mouse buttons and gamepad buttons held and newly pressed, cursor position, pointer motion, wheel and gamepad axes. The shell collects events between ticks (a press is seen by exactly one tick, however render frames and ticks interleave), and each command passes through the recorder / player before it is written into `key`, `key_press`, `mouse`, `mouse_held` and `mouse_press`. So a log replays a 3D run exactly, and the same stream is where a remote player's input would arrive. Logs are stored like saves (§7.11): a file natively, a localStorage key in the browser. The format is v2 (`TWE-REPLAY v2`, adding mouse motion, wheel and the gamepad to each line); v1 logs still play.

**Always-on input ring.** v1.0.1 Session 10 adds a 30-second circular buffer that captures every frame's input regardless of explicit `replay.record` state. When the runtime crashes (any panic), the crash reporter writes a sibling `twec-crash-<secs>-<pid>.replay` next to its `.log`. Reproduce the bug with:

```bash
twec replay <repro-script.twe> twec-crash-<secs>-<pid>.replay
```

The replay halts automatically at end-of-file and the script continues with live input from then on. The ring file format is the same line-based replay log; it's grep-friendly + diff-friendly + zero-dependency to parse.

### 7.20 Open-world spatial + terrain  *(Phase 32 — `twec play3d` data side)*

> **Experimental since 2026-09-27 (web3d-M0).** `world.*` and `terrain.*` install only with `cargo build --features experimental`; the renderer never consumed these structures. Their pure-Rust data structures (`spatial`, `cull`, `lod`, `instance`) move into the `twe-kernel` crate in web3d-M2, and spatial queries return to the default surface as `entities.near(...)` in M3. See [`changes/2026-09-27-web3d-pivot.md`](changes/2026-09-27-web3d-pivot.md).

Phase 32 shipped the data-side of open-world rendering: spatial queries, chunk streaming, LOD chain selection, terrain heightfield, frustum culling, and per-asset instance bucketing. The wgpu render-pipeline integration that *consumes* these structures is a follow-on dev cycle (`docs/changes/2026-05-10-phase-32-closeout.md`); the script-facing API surface below is stable today on the tree-walker and the bytecode VM (v1.0.2 Session 9 pins the VM-side parity).

The full surface is 35 builtins split across two namespaces. Worked examples below come from `examples/experimental/openworld_demo.twe`.

#### 7.20.1 `world.*` — spatial query, streaming, LOD, culling, instancing

```twe
# Spatial registration + query (loose-grid for dynamic objects;
# median-split BVH for static).
world.spatial_insert_dynamic(id, x, y, z)
world.spatial_insert_static(id, x, y, z)
world.spatial_remove(id)
world.spatial_update(id, x, y, z)
world.spatial_query_radius(cx, cz, r)       # returns list[int] of ids
world.spatial_query_box(min_x, min_z, max_x, max_z)
world.spatial_clear()

# Per-frame visibility — frustum culling against the loose grid + BVH.
world.cull_frustum(view_proj)               # returns the visible-id subset
world.add_occluder(aabb)                    # honest deferral; today: no-op
world.cull_with_occluders(view_proj, eye)   # ditto

# LOD chain selection per entity class.
world.set_lod_chain("Tree", assets, switches)  # N assets, N-1 switch distances
world.lod_for_distance("Tree", 150.0)       # → "tree_mid.glb"
world.lod_index_for_distance("Tree", 150.0) # → 1
world.clear_lod()

# Chunk streaming. The runtime returns load/unload lists; the script
# does the actual I/O via `texture()` / `mesh()`.
world.stream_radius_meters(rad)
world.stream_update(cx, cz)                 # returns {to_load, to_unload}
world.stream_resident_chunks()
world.stream_clear()

# Per-asset instance bucketing for indirect draws.
world.instance_register("tree_mid.glb")
world.instance_push("tree_mid.glb", x, y, z)
world.instance_assets()                     # ordered list of registered keys
world.instance_transforms(asset)            # flat list[float] xyz triples
world.instance_clear()

# Ergonomic helpers — composition shortcuts over the primitives above.
world.entity_lod(id, class, eye_x, eye_y, eye_z)
world.world_to_lod(class, asset)
world.distance_xyz(ax, ay, az, bx, by, bz)
```

#### 7.20.2 `terrain.*` — chunked heightfield

```twe
terrain.set_chunk_size(64.0)                # meters per chunk side
terrain.set_chunk_resolution(33)            # height samples per side
terrain.set_chunk(cx, cz, heights)          # row-major list[float], len = res * res
terrain.has_chunk(cx, cz)                   # → bool
terrain.height_at(x, z)                     # bilinear-interpolated, or nil outside loaded chunks
terrain.normal_at(x, z)                     # central-difference, returns (nx, ny, nz)
terrain.clear()
```

The heightfield is XZ-only (Y is up). Worked example from `openworld_demo.twe`:

```twe
terrain.set_chunk_size(64.0)
terrain.set_chunk_resolution(33)
for cx in -32..=32:
    for cz in -32..=32:
        terrain.set_chunk(cx, cz, generate_chunk_heights(cx, cz))

let ground_y = terrain.height_at(player.x, player.z)
```

Honest deferrals tracked in `docs/changes/2026-05-10-phase-32-closeout.md`: SAH-optimal BVH build, 3D loose-grid (XZ-only today), LOD smooth transitions, streaming asset cache, occlusion culling proper, 50k-prop / 500-NPC integrated bench, the wgpu render-pipeline integration itself.

### 7.21 2D physics / collision  *(hand-rolled, std-only)*

Stateless 2D collision queries — no `rapier2d` dependency (2026-06-01 design decision). A box is the 4-tuple `(x, y, w, h)` with `(x, y)` the top-left corner (matching `tilemap_aabb_touches`). These are the primitives a Vampire-Survivors / platformer needs; a broad-phase grid and rigid-body dynamics are deferred follow-ons.

```twe
# AABB overlap (edge-touching boxes do NOT overlap).
physics2d.overlap((0, 0, 10, 10), (5, 5, 10, 10))   # true

# Minimum translation vector to push box a out of box b along the
# axis of least penetration — the resting-contact / depenetration step.
physics2d.resolve((0, 0, 10, 10), (5, 0, 10, 10))   # (-5.0, 0.0)

# Swept AABB: move `box` by `vel` against a list of solids. Returns
# {hit, t, nx, ny} — t in [0,1] is the fraction of vel before contact
# (hit=false, t=1 if clear); (nx, ny) is the surface normal for sliding.
let h = physics2d.sweep((0, 0, 10, 10), (20, 0), [(15, 0, 10, 10)])
if h.hit:
    player.x += 20 * h.t          # stop at the wall
    # cancel velocity along the normal, keep the tangent → slide

# Circle queries — the cheap radius tests action games lean on.
physics2d.circle_overlap((px, py), 12, (ex, ey), 8)        # pickup range → bool
physics2d.circle_hits((px, py), 90, enemy_boxes)           # aura → list[int] of indices

# Broad phase: a spatial-hash grid so M bullets vs N enemies isn't
# O(M·N). Build once per frame from a box list (each box's index is its
# id), query per object, then free. Results are sorted candidate indices
# (still run narrow-phase overlap on them).
let grid = physics2d.broadphase(enemy_boxes, 64)   # 64 = cell size
for b in bullets:
    for i in physics2d.grid_query(grid, bullet_box(b)):
        if physics2d.overlap(bullet_box(b), enemy_boxes[i]): hit(i)
physics2d.grid_near(grid, (px, py), pickup_radius)  # candidates near a circle
physics2d.grid_free(grid)                            # release (querying after free errors)

# Dynamic motion: integrate a body by velocity (units/sec) over dt
# against static solids, stopping at contacts and sliding along them.
# Stateless — the script owns position/velocity. Apply gravity first.
e.vy += GRAVITY * dt
let m = physics2d.move_and_slide((e.x, e.y, e.w, e.h), (e.vx, e.vy), dt, level_solids)
e.x = m.x; e.y = m.y; e.vx = m.vx; e.vy = m.vy   # vy is 0 after landing
if m.on_ground and jump_pressed: e.vy = -JUMP    # m.on_ground / on_wall / on_ceiling

# Rigid-body-lite impulse response (linear; mass + restitution). Stateless.
# `bounce` reflects a velocity off a static surface (normal points away
# from it); restitution 1 = elastic, 0 = killed.
ball.vel = physics2d.bounce(ball.vel, wall_normal, 0.9)

# `collide` resolves a two-body collision (mass-weighted, momentum-
# conserving) along the line of centers — e.g. enemies shoving each other.
let r = physics2d.collide((a.x, a.y), (a.vx, a.vy), a.mass,
                          (b.x, b.y), (b.vx, b.vy), b.mass, 0.4)
a.vx = r.v1x; a.vy = r.v1y; b.vx = r.v2x; b.vy = r.v2y
```

Angular dynamics (rotation/torque) and joints are intentionally out of scope — the linear primitives above cover the 2D arcade / platformer / physics-toy genres Twe targets without a stateful rigid-body world.

---

## 8. Error model

### 8.1 Diagnostic categories

- **Syntax errors:** the source is not a valid Twe program. Reported at parse time.
- **Type errors:** in strict / verified modes only; in non-strict, type-related issues that *can* be proven to fail are reported, others are deferred.
- **Runtime errors:** raised during execution. Include nil-access, division by zero, index out of bounds, dimensional mismatch caught at runtime.

### 8.2 Diagnostic structure

Every diagnostic has:

- `kind` — one of the above categories.
- `severity` — `error`, `warning`, `info`, `hint`.
- `span` — file, line, column, length.
- `message` — human-readable.
- `suggested_fix` — optional structured fix the user (or LLM) can apply.

In verified mode, all diagnostics emit as JSON. See `02-type-system.md`.

### 8.2a Habits from other languages  *(2026-11-21)*

Writing Twe's agent skills (`skills/`, an Agent Skills package that teaches coding agents to
write Twe) meant listing the traps programmers and models fall into coming from Python, Lua,
GDScript or JavaScript. Each was checked against the runtime; the ones `twec verify` missed are
now reported. Like `kind_check` (§2.5.7), the new pass (`src/habit_check.rs`) reports only what it
can prove, so a program that runs never gets one of these.

| Kind | Severity | Reported for |
|---|---|---|
| `call-error.arguments` | error | a builtin called with arguments that can't bind (too many, an unknown or repeated keyword, a missing one): `random.int(0, 10)`. Same rules as the runtime, against `twec stdlib`'s parameter names; builtins listed with no parameters check their own |
| `condition-always-true` | warning | an `if` / `elif` / `while` / predicate / `if`-expression / comprehension condition that is a number, string, list, tuple, range, `nil`, entity, percent or quantity, which is never `false` (§2.5.3) |
| `condition-always-false` | warning | `not` of one of those |
| `type-error.string-join` | error | `+` between a string and a non-string, or `-` / `*` / `/` with a string |
| `scope-error.wait` | error | `wait` / `then` in a handler that runs to completion (`on update`, `on render`, `on Class.death`, a state's `every`, key, predicate and `on exit` handlers); they pause only a state's entry body |

A name's type is known when every value written to it anywhere in the file (`let` / `var`,
fields, `name = ...`, `x.name = ...`) has one known type, and it is never a parameter, loop
variable, function, class or import. Self-reference is settled by assumption: the writes that
don't mention the name propose a type, and if every write keeps that type when the name is
assumed to have it, it always does (`var kills = 0` / `kills = kills + 1` is a number).

Names that don't exist get the Twe spelling instead of "declare it": `len` → `xs.length`, `range`
→ `0..<n`, `True` / `False` / `None` / `null` → `true` / `false` / `nil` (with a `fix` patch),
`abs` / `min` / `max` / `sqrt` / `floor` → `math.*`, `str` → interpolation
(`resolve::HABIT_NAMES`). The lexer explains a bare `%` (use `math.mod`) and `f"..."`; the
parser explains `on key_press.x:` outside a state.

On its first run over the 217 programs in the repository, the pass found two shipped bugs:
`examples/action3d` drew `"Slain: " + kills` in `on render()`, which failed every frame, so the
reference game's HUD and its rope bridge never drew (the bridge then hit a second error, a
3-tuple `cube` colour, fixed by §4.9a's one colour form); and `examples/experimental/openworld_demo.twe` passed `text()` a `value:` it doesn't
take. Nothing else was flagged.

### 8.3 Error handling

Twe uses **return-typed errors** for recoverable failures and **panics** for unrecoverable ones.

```twe
function read_config() -> Config | Error:
    let raw = io.read_file("config.json")
    match raw:
        Ok(text): return parse_config(text)
        Err(e):   return Error(e)

# panics terminate the current fiber:
assert(hp >= 0, "hp went negative — that's not supposed to happen")
```

Twe does **not** have try/catch in v0.1. The `match` form is the only way to handle a `T | Error`. Reasoning: try/catch hides control flow; explicit handling is clearer for both humans and LLMs.

---

## 9. Modules and scoping

### 9.1 File = module

Each `.twe` file is a module. The module's name is its filename (without extension). All top-level declarations are exported by default; prefix with `_` to mark as private (`function _internal_helper(...): ...`).

A module's functions and methods resolve free names in **their own module's** globals, even when called from another file: `calc.triple(5)` from `main.twe` uses `calc.twe`'s `helper` and `scale`, not `main.twe`'s *(web3d-M1; before, they resolved in the importer and failed)*. `import` works identically under `twec run <file>`, `twec run <dir>`, `twec play` and `twec play3d`.

### 9.2 Imports

```twe
import "ai/brain"            # binds `brain`: brain.think(x), brain.SOME_CONST
import "units" as u          # binds `u`
spawn u.Bot at vec3(0, 0, 0) # spawn a class the module declares (Lanternfall E5)
```

`import "<path>" [as name]` binds the module as an object named after the path's last segment (or `name`); its top-level `let` / `var` / `function` / `entity` / `visual` / `particles` declarations are its fields. Modules are loaded, and their top levels run, before the importing file's, in dependency order; cycles are an error that names the chain. There is no dynamic import.

**What a module may do at its top level.** A module's top level runs in its own environment, which nothing ticks or draws. So a module declares classes, functions and values; the main file owns the world. A module that spawns an entity, declares a `scene`, or registers a top-level `on update` / `on render` / `on X.death` handler is refused at load with an error saying so (Lanternfall E5; before, they silently never ran). `spawn module.Class` in the main file spawns a module's entity; its methods resolve free names in the module's globals (§9.1).

A module's `visual` and `particles` blocks work as materials and emitters anywhere in the game, as if declared in the main file *(Lanternfall G0; before, a look using a module's visual failed with "not a visual block")*.

**Don't reuse a stdlib name at a module's top level.** A module that defines its own `panel` (or any other builtin's name) doesn't export it, and calls to `panel` inside the module still reach the builtin. Pick another name (`twec verify` doesn't warn yet).

*Not implemented:* the `import math` / `from inventory import Sword` forms sketched in earlier drafts.

### 9.3 Module path resolution

`import "a/b"` in `dir/file.twe` loads `dir/a/b.twe`: paths are relative to the importing file, with `/` separators; `..` and leading `/` are rejected. `twec run <dir>` also consults `twe.toml` dependency paths and search paths.

**Built games carry their modules** *(Lanternfall E5)*. `twec build` (`.exe`, `--target web`, `.twebundle`) packs every module the main file imports, transitively, into the game's bundle under its path relative to the project folder (`ai/brain.twe`), and a built game loads them from there — so a multi-file game runs the same in the browser and as a shipped `.exe` as under `twec play3d`. A missing module fails the build at the `import` that names it (`main.twe:2:1`); a module outside the project folder is a build error. Before, built games ignored imports ("single-file today").

A package manager (`twec add <pkg>`) is deferred.

---

## 10. Reserved words and operators

### 10.1 Keywords

Reserved (cannot be used as identifiers):

```
and       elif      from      let       on        super     while
ai        else      function  list      or        then      yield
as        entity    global    map       particles tilemap
break     every     if        match     return    type
choice    extends   import    modifier  save      var
continue  false     in        nil       scene     visual
dialogue  fn        inventory not       self      wait
do        for       item      of        set       state
true      look
```

`look` was added in web3d-M3 (§4.9a).

Total: roughly 50 keywords. This is at the high end for a small language. Some (like `do`, `then`) may be cut after Phase 2 reveals which are unused.

### 10.2 Operators

Arithmetic: `+ - * / % ^`
Comparison: `== != < > <= >=`
Logical: `and or not`
Range: `.. ..<`
Assignment: `= += -= *= /=`
Member / call: `. ( ) [ ]`
Type: `:` (annotation) `?` (optional) `|` (union)
Block: `:` (block start) `->` (transition / function return type)
Other: `...` (rest), `?.` (optional chaining), `=>` (map literal)

### 10.3 Reserved punctuation

`#` (comment), `"` (string), `'` (reserved for future use, e.g. character literals), `` ` `` (reserved), `@` (reserved for attributes / decorators in v0.2+).

---

## 11. Future work

Items deliberately deferred from v0.1, in rough priority order for later versions:

| Feature | Target version | Notes |
|---|---|---|
| Strict type checking mode | v0.2 | See `02-type-system.md` |
| Verified mode (LLM JSON diagnostics) | v0.3 | The differentiator |
| User-defined generics | v0.2 | Built-in collections only in v0.1 |
| Native code generation | v0.3 | Luau-style bytecode → machine code |
| Module / package manager | v0.2 | `twec add <pkg>` |
| Multi-threading / worker tasks | v0.4 | Single-threaded VM in v0.1 |
| Sandboxing for UGC | v1.0 | Roblox-style |
| Determinism for netcode | v1.0 | Hard guarantees |
| Decorators / attributes (`@deprecated`, `@inline`) | v0.2 | `@` is reserved |
| Macros / metaprogramming | uncertain | Possibly never |
| First-class fiber values | v0.2 | Currently scoped to declaration |
| Pattern matching beyond unions | v0.2 | Match guards, deep patterns |
| `try` / `catch` | uncertain | `T | Error` matching is sufficient for now |
| Reflection / introspection API | v0.3 | Useful for tooling |

---

## Appendix A — Worked example: parsing Example 2

This appendix shows how the parser handles Example 2 from `01-examples.md`, top to bottom. It exists to make the grammar concrete.

Source (excerpt):

```twe
item Sword:
    damage: 10..15
    crit_chance: 5%
    weight: 3kg
    rarity: common
    on_hit(target):
        target.damage(self.damage.roll())
```

Token stream (partial):

```
KEYWORD("item")  IDENT("Sword")  COLON  NEWLINE
INDENT
IDENT("damage")  COLON  RANGE_LIT(10, 15)  NEWLINE
IDENT("crit_chance")  COLON  PERCENT_LIT(5)  NEWLINE
IDENT("weight")  COLON  UNIT_LIT(3, "kg")  NEWLINE
IDENT("rarity")  COLON  IDENT("common")  NEWLINE
IDENT("on_hit")  LPAREN  IDENT("target")  RPAREN  COLON  NEWLINE
INDENT
IDENT("target")  DOT  IDENT("damage")  LPAREN
  KEYWORD("self")  DOT  IDENT("damage")  DOT  IDENT("roll")  LPAREN  RPAREN
RPAREN  NEWLINE
DEDENT  DEDENT
```

Parsed AST (sketch):

```
DeclarativeBlock(
  kind: "item",
  name: "Sword",
  extends: None,
  members: [
    Field("damage", type: inferred, value: RangeLit(10, 15)),
    Field("crit_chance", type: inferred, value: PercentLit(5)),
    Field("weight", type: inferred, value: UnitLit(3, "kg")),
    Field("rarity", type: inferred, value: Ident("common")),
    Method(
      name: "on_hit",
      params: [Param("target", type: inferred, default: None)],
      body: [
        ExprStmt(MethodCall(
          recv: Ident("target"),
          method: "damage",
          args: [MethodCall(
            recv: FieldAccess(Ident("self"), "damage"),
            method: "roll",
            args: []
          )]
        ))
      ]
    )
  ]
)
```

This AST is the canonical, round-trippable form. The formatter regenerates source from this AST; the bytecode compiler (Phase 3) will consume it as input.

---

## Appendix B — Open design questions

A non-exhaustive list of unresolved questions that need answering before Phase 1 is locked:

1. ~~**Should `say <actor>: "..."` be a keyword form or a special-cased method call?**~~ **Resolved 2026-04-29:** keyword form. `say` is lexed as a keyword and parsed as `Stmt::Say { actor: Option<Expr>, text: Expr }`. Both forms (`say "text"` and `say <actor>: "text"`) work. Phase 5 task 3 ships this in the tree-walker.
2. **Should `then` be a real keyword?** It appears in `telegraph(...) then if player.in_zone: ...` (Example 10). May be a parse hazard. Tentative: yes, but only in expression position after specific runtime functions that return a future.
3. **Should percent be its own type or a `float` with a unit?** Tentative: own type (`percent`), with explicit conversion. Cleaner semantics.
4. **Should array literals use `[...]` or `list(...)`?** `[...]` is universal. Going with `[...]`.
5. **Should the language enforce one indentation width per file, or be flexible?** Flexible within a project, but the formatter normalizes to four spaces. Mixing tabs and spaces is rejected.
6. **Should `entity` instances be reference-typed or value-typed?** Reference-typed (entities are heavyweight). Plain records (`{ x: 1, y: 2 }`) are value-typed.
7. **Should there be a `const` keyword for compile-time constants?** Tentative: no; `let` at module scope with a literal initializer is implicitly const-evaluable. Promote to `const` only if needed.

These will be resolved during Phase 1 implementation, with each answer documented in a design-change note.

---

## Document history

- v0.1.0-pre, 2026-04-27: initial draft. Sections 1–10 complete; section 11 listed; appendices A and B drafted.

---

*This is the spec. Everything else exists to support it.*
