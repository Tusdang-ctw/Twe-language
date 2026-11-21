# The Twe journey

A dated record of how Twe was built, from the first commit on. It's written as source material for anyone telling Twe's story, whether an article, a talk or a launch post, so it keeps the setbacks alongside the wins.

Every entry points at its evidence: the closeout notes in [`changes/`](changes/) and the git history. Numbers are measured, never estimated, and each one names what it measured.

**Maintenance rule:** add an entry whenever a milestone closes or something notable happens, in the same commit. Don't rewrite history; add corrections as corrections.

---

## At a glance (as of 2026-09-28)

| | |
|---|---|
| First commit | 2026-04-27 (`phase-0: lock in design docs`) |
| Commits | 274 |
| Rust source | ~66,000 lines |
| Tests | 940, real Twe programs plus unit tests, all green |
| Example games / programs | 41 single-file + 12 multi-file projects |
| Design and closeout notes | 76 in `docs/changes/` |
| Built by | one developer working with Claude (Anthropic's AI model) through Claude Code |

---

## Timeline

### Act I: a language in a week (2026-04-27 → 2026-04-29)

- **Day 1, 2026-04-27.**
  - The design documents were locked before any code: five principles in strict priority order ("game concepts are first-class", "one obvious way", "no silent footguns", "AI-legible by design", "engine-native"), plus ten example programs declared to be *the spec*.
  - The same day brought the Rust workspace, a hand-written lexer and the first tokens of Example 1.
- **2026-04-28: Phase 2, a vertical-slice game.** Building a real game in the new language produced a 15-item "frustration list", which drove Phase 3's design corrections: keyword arguments, `on update(dt)` inside states, and value-returning `and`/`or`.
- **2026-04-29: Phases 3–6 closed.** In three days Twe had all of these:
  - a bytecode VM;
  - `twec fmt`;
  - a tree-sitter grammar and a language server;
  - Hindley–Milner type inference with dimensional units (`5m + 3s` is an error);
  - cooperative fibers;
  - dialogue;
  - a first 3D renderer;
  - strict mode and a tutorial.

  427 tests.

### Act II: shipping features (2026-04-30 → 2026-06-02)

- **Phase 8.5 (closed 2026-05-01): NaN-tagged 64-bit values and a tracing garbage collector,** following *Crafting Interpreters* ch. 30. The honest result: the 3× VM speed-up target was **not** met, and the closeout says so.
- **Phase 9 (closed 2026-05-04): procedural visuals.** `visual` blocks compile to WGSL shaders; a procedural fire shader written in Twe renders end to end.
- **Phases 10–12 (closed 2026-05-04/05):**
  - UI widgets, a pause menu, settings, localization;
  - a crash reporter and profiler;
  - `twec build`, which produces a self-extracting Windows `.exe` that runs a game with no Twe install.
- **Phases 13–16 (2026-05-06):** modules, `twec verify` with machine-readable JSON diagnostics, `@deprecated`, and `survive_beta`, a 1,264-line Vampire-Survivors-style game built in Twe.
- **Phases 17–26 (2026-05-07):** the 3D commercial arc:
  - glTF models, textures, rapier physics;
  - point lights, shadow maps, GPU skinning;
  - HDR with ACES tonemapping, frustum culling.
- **Phases 27–41 (2026-05-09 → 05-11):**
  - **Genuinely implemented:** genre examples, bloom, cascaded shadows, fixed-timestep physics, replays, LAN lockstep netcode, open-world spatial structures.
  - **LLM tooling** (Phase 33): an MCP server, a GBNF grammar export for constrained decoding, fixes attached to `verify` diagnostics, a benchmark harness.
  - **Scaffolding only:** a second wave (rollback netcode, mobile, consoles, MMO, Workshop) shipped mostly *interfaces without working runtimes*. This mattered later (Act III).
- **v1.0.1 / v1.0.2 (closed 2026-05-18 / 05-26):** the polish releases: procedural VFX, tweens, 2D lighting, save migrations, localization plurals, `twec doctor`. 1,004 tests.
- **2026-06-01: the VM strategy decision.** The bytecode VM was measured to be *slower* than the tree-walker on the game-representative benchmark, so the tree-walker became the canonical runtime.

### Act III: the audit and the Web3D pivot (2026-09-27 → )

- **2026-09-27: an in-depth audit.** Stepping back produced uncomfortable findings:
  - **A memory-safety bug:** a garbage-collector use-after-free, reproducible by iterating a list comprehension while allocating.
  - **Dynamic scoping:** a `let` inside a function leaked into globals, and callees could see their caller's parameters.
  - **Scaffolding presented as features:** mobile, console, MMO and rollback were stubs.
  - **3D had been crashing:** `twec play3d` had crashed on its first frame for four months without any test noticing, because no test rendered anything.
- **The pivot** ([`changes/2026-09-27-web3d-pivot.md`](changes/2026-09-27-web3d-pivot.md)), set against a researched *Web3D Engine Architecture Expert Brief*:
  - **New target:** Twe becomes a **browser-first 3D language + engine**, one Rust + wgpu kernel running on WebGPU in Chrome and natively.
  - **New v1.0 goal:** a top-down 3D "survivors" game at 60 fps in Chrome.
  - **Plan:** seven milestones, M0–M6, with hard exit criteria; scaffolding moved behind `--features experimental`, and the README stopped claiming it.
- **M0, truth and safety (closed 2026-09-27):**
  - GC soundness, with a stress mode that poisons freed memory and a 1,000-seed differential fuzzer;
  - shipping-bug fixes;
  - the browser build compiling again.
- **M1, a correct and faster interpreter (closed 2026-09-28):**
  - **Lexical scoping** through a resolver pass, in the tradition of *Crafting Interpreters* ch. 11.
  - **The interpreter got 2.8–4× faster.** The entity-update benchmark went from 1,205 to 313–373 ns.
  - **The bytecode VM was deleted** (−8.5k lines), because keeping two runtimes meant every semantic change landed twice.
- **M2, the engine in the browser (closed 2026-09-28):**
  - The renderer was extracted into a kernel that knows nothing about Twe syntax, with a WebGPU browser shell and `twec build --target web`.
  - `hello_3d` runs in Chrome at **142–145 fps** (a 144 Hz display).
  - **Bugs found on the way:** Chrome's shader compiler rejected a shadow-sampling call that desktop drivers accepted (a black screen until fixed), and wgpu had to be upgraded from 22 to 30.
- **M3, entities at scale (in progress, started 2026-09-28):**
  - **The benchmark** is 5,000 enemies seeking the player (`examples/swarm_3d.twe`). The baseline in Chrome was **39–49 fps**.
  - **`look:` blocks** are a new language construct: an entity *declares* how it looks, and the engine draws it with no per-entity script. The frame rate jumped to **114–127 fps**.
  - **A browser CPU profile** showed 18% of each frame going to clock reads, a garbage-collector detail invisible in native benchmarks. Fixing it brought the swarm to **134–141 fps**.
  - **Interpreter work, by measurement.** The plan said to rebuild entity storage as columns (SoA), but measurement showed per-entity dispatch was only ~4% of the cost. So the work went where the profile pointed, in eleven measured steps:
    - names resolved to slots instead of looked up by string;
    - globals and fields read through cached positions;
    - tuples (every `vec3`) allocated once instead of three times.
  - **Result:** one enemy's update went from **2,459 ns to 668 ns** natively (3.7×). In wasm, the script tick for 5,000 enemies went from ~8 ms to a **4.3 ms median**, against a 4 ms goal.
  - **A HUD in 3D (2026-09-28).** Health bars and score text draw over the 3D scene, the last feature a survivors game needed from M3.
  - **Procedural surfaces reach the game (2026-09-28).** `material: Fire` paints an entity's mesh with a `visual` block, the code-only shader system from Phase 9, now compiled into the 3D renderer. The headline "procedural visuals from code" feature now works in the game itself, not only in a standalone viewer.
  - **`look:` learns to turn (2026-09-28).** `facing` rotates an entity on the GPU, shadows included, and `math.atan2` points it along its heading.
  - **M3 closed (2026-09-28)** with 5,000 enemies at 134–141 fps in Chrome, and new language surface: `look:` with mesh, tint, scale, facing and material. Missed honestly: the wasm tick sits at 4.3 ms against a 4 ms goal.
  - **Stopped deliberately, 7% short of the 4 ms wasm goal.** The frame-rate goal was already met with room to spare, and the next step (compiling to closures) would mean rewriting how suspended code resumes. That is kept in reserve until a real game needs it.

---

- **2026-09-28: the bar is raised to "better than Three.js."**
  - **The decision:** asked whether the plan covered graphics quality, the honest answer was no. Twe's renderer was behind Three.js on image quality. The maintainer set the new bar, "better and more advanced than Three.js", with no deadline.
  - **The plan:** a new milestone, M7, was written into the plan. Tier 1 is parity: physically based materials, environment lighting, anti-aliasing, AO, post-processing. Tier 2 goes beyond: GPU-driven rendering for 100k instances, hundreds of lights, a million GPU particles, and procedural materials written in Twe code.
  - **The test:** measured against Three.js with the same assets on the Khronos glTF sample scenes, with published image-error numbers. Where Twe loses, it will say so.

- **2026-09-28: M4 opens, and the game exists.** `survive3d`, the top-down 3D survivors game that defines v1.0, is playable: waves, a boss, three weapon types, XP and level-ups, pause, game over and restart. A headless test plays a whole run with scripted keys.
  - **It found four engine gaps, all fixed the same day:** menus couldn't draw in 3D; the browser only knew 11 keys; a documented math function didn't exist; and 3D colours had always been washed out, because colours were never converted from the sRGB values authors pick.

- **2026-09-28: M4 finished in code, the same day it opened.** `survive3d` became a real small game, and the engine grew what that took.
  - **In the browser:** sound, saved best runs, pausing when you switch tabs, mouse and gamepad, a clickable upgrade picker, and a loading screen with a progress bar.
  - **An animated hero:** a walking character built entirely from code, like the game's sound effects. No art tools were used.
  - **A net-ready spine:** every input now reaches the game as one command per simulation tick, so any run can be recorded and replayed exactly. Building it fixed a real bug: on 144 Hz screens, key presses could vanish or count twice.
  - **Soak-tested:** a scripted player ran ten 10-minute sessions natively and ten in WebAssembly, dying and restarting 3–6 times each, with no crash and no memory growth. The native and browser builds played the *same* sessions move for move: deterministic across machines, which replays and multiplayer depend on.
  - **Inside the editor:** TweEngine Studio now runs the game in a panel beside the code and reloads it on every save.
  - **Still to do by hand:** the itch.io upload. The 1 MB build is ready.

- **2026-09-29: M7 opens with the engine's plumbing.** Before adding any of the effects that should beat Three.js, the renderer was rebuilt around a *render graph*: each frame declares its passes and what they read and write, and the engine works out order, drops unused work, and shares GPU memory between passes. The proof it changed nothing: every test image came out byte-for-byte identical. The plan puts a measurement harness next, so every later graphics feature is scored against Three.js with numbers, not screenshots.

- **2026-09-29: the scoreboard.** Before improving a single pixel, Twe got an honest scoreboard. Twelve standard 3D test scenes from the Khronos group are rendered by Twe and by Three.js from identical files, and each image is scored against a Hollywood-grade path-traced reference with NVIDIA's ꟻLIP image metric. The starting score: **Twe 0.348, Three.js 0.186** (lower is better); Twe's error is about twice Three.js's. The table is committed, so every future improvement shows up as a number in the project history. Its first run already caught a real Twe bug: models with many materials were painted with just one.

- **2026-09-29: real materials.** Twe's renderer learned physically based materials: metal that looks like metal, bumpy surfaces from normal maps, glowing parts, textures that tile and rotate as the model's author intended, and a separate material for every part of a model (before, a whole model wore one texture). On the scoreboard Twe went from 0.348 to **0.295** (Three.js: 0.186), about a third of the gap closed, and on one test scene it now ties Three.js. What's left is mostly lighting from the environment, the next step.

- **2026-09-29: lit by the world around it.** Twe learned image-based lighting: a panoramic HDR photo of a room or a sky now lights the scene, with shiny surfaces reflecting it and rough ones glowing with its colours, the technique behind every modern game and product viewer. The scoreboard went from 0.295 to **0.198**; Three.js scores 0.186. The gap that started at 0.162 is now 0.012, and on one scene Twe scores better than Three.js. The scoreboard also caught a quiet bug: models without surface normals had been lit as if every face pointed at the ceiling.

- **2026-09-29: smooth edges, and an honest non-result.** Twe's 3D now renders with anti-aliasing (4× MSAA always, plus optional temporal AA that also calms shimmering highlights). The surprise was on the scoreboard: MSAA moved the score by essentially nothing, because at the benchmark's resolution edges are a sliver of the image. The notes say so plainly. Error maps showed the real remaining gap is in glossy reflections and missing material types, which set the agenda for the next sessions.

- **2026-09-29: shadows that behave like light.** Shadows in Twe used to be hard-edged and fixed around the camera's target. Now the sun's shadows are soft the way real ones are: crisp where a crate meets the floor, blurring as they stretch away. They're also fitted to what the camera sees, so they stay sharp up close and don't shimmer as the camera moves. Torches and lamps can cast shadows too, in every direction. The scoreboard didn't move, and the notes explain why: the benchmark scenes are lit by their surroundings, not by lamps. This one is judged by tests and by eye.

- **2026-09-29: level with Three.js.** Twe learned ambient occlusion, the soft darkening where surfaces crowd together: under a helmet's brim, where a pillar meets the floor. It also gained lens-like glow around bright lights, eye-like adaptation to dark and bright scenes, and two more film curves. On the scoreboard, Twe's average error dipped below Three.js's for the first time: 0.1850 against 0.1857. The notes call it what it is, a tie within noise, measured with a feature switched on that the Three.js setup doesn't use. The same session caught a bug that had hidden for four sessions: every built-in sphere was being drawn inside out.

- **2026-09-29: a camera, not just a renderer.** Twe's 3D can now behave like a camera: it focuses at a distance and blurs the rest as a real lens of that size would, streaks the image when the camera whips around, and takes a colour grade from the same `.cube` files film colourists use. Each of these has an easy wrong version, and the tests caught two: blur leaking around a sharp object's edges, and motion streaks that smeared inward instead of across the background.

- **2026-09-29: glass and mist.** Twe's 3D learned see-through things (a colour with less than full opacity now shows what's behind it, drawn far-to-near so the layers stack correctly) and fog that pools near the ground and clears as you look up, glowing where the sun shines through. Checking against the reference images turned up a curiosity: the "ground truth" renders treat some cut-out panels as see-through, which neither Twe nor Three.js does, because the spec says otherwise.

- **2026-09-29: velvet, lacquer, soap film and glass.** Twe now reads the parts of the glTF format that describe fancy materials: the soft sheen of velvet, a clear lacquer coat over a painted surface, the rainbow shimmer of a soap bubble, and real glass that bends and tints what's behind it. On the scoreboard Twe's average error now ties the best renderer in the reference set (Khronos's own sample viewer) and sits clearly ahead of Three.js. Along the way, a stress check found an intermittent crash in the test suite that predates this work, which the notes chase down.

- **2026-09-30: don't draw what nobody can see.** Twe's 3D now asks the graphics card to skip objects that are off-screen or hidden behind something else, checked with a small pyramid of depth images, before drawing them. On this laptop's built-in graphics chip, 100,000 cubes behind a wall went from 23 to under 9 milliseconds a frame. The same measurements showed something more embarrassing: every 3D game had been running on the laptop's weaker built-in graphics instead of its real graphics card. That's fixed too.

- **2026-09-30: a thousand candles.** Twe's 3D scenes used to allow eight lamps. Now they can hold a thousand, because the view is split into thousands of small boxes and each spot on screen only pays for the few lights near it. Lights can be spotlights too, and when many lamps want to cast shadows, the ones nearest the player get them. A pleasant side effect: scenes with no lamps at all got faster, because every pixel used to check eight empty lamp slots.

- **2026-09-30: a million sparks.** Twe's `particles` blocks, the language's built-in way to describe sparks, smoke and embers, now run on the graphics card in 3D. The same few lines of Twe that describe one spark are translated into a GPU program, so a million of them fly at once, and with `collide: true` they bounce off the floor and walls. The translator refuses anything the GPU version would do differently from the normal one, down to how dividing whole numbers rounds, and those blocks simply keep running the old way. Fixing the first version's slowness on the laptop's built-in graphics chip came down to one insight: soft round sparks don't need anti-aliasing. Removing it made them four times faster.

- **2026-09-30: mirrors and sunbeams.** Two classic effects arrived together. Shiny floors and metal now reflect the scene around them, by following each reflected ray through the picture already drawn. Fog can now be lit point by point, so sunlight cuts visible beams between pillars and lamps glow in the mist. On the scoreboard Twe's error fell from 0.1800 to 0.1773, ahead of every renderer in the reference table, including Khronos's own viewer; the notes flag that the comparison gives Twe two effects the Three.js setup doesn't use. The session also caught a false alarm: a slowdown blamed on the new code turned out to be the laptop's graphics chip running hot. Re-measuring the old code showed it.

- **2026-09-30: surfaces written in code.** Twe's oldest promise, "a fire effect in pure code, no texture file", grew up. A `visual` block can now describe a whole material: colour, bumps, shininess, metal, glow. It can also reshape the mesh it is drawn on: water ripples, lava rock swells, a crystal grows spikes, and their shadows move with them. The new demo courtyard has no image files at all. Two quieter findings came with it. The error checker had never actually looked inside visual blocks, although the docs said it did; now it does, down to "you gave roughness a pair of numbers". And the handwritten materials render at half the cost of the default plain surface, which reads nine blank textures it doesn't need.

- **2026-09-30: the slice gets its looks, and the stress test tells the truth.** `survive3d` now lights its arena from a sky computed in code, casts soft shadows, flickers with torches, and its floor, slimes and gems are all procedural materials. The harder half was the stress scene: 100,000 moving blocks, 500 lights, a million particles. Its first run in Chrome managed half a frame per second. Measuring found three separate culprits. The million particles had quietly fallen back to the slow path because of a single global variable. The renderer re-hashed a shader's source code for each of 100,000 draws. And one proud "97 fps" reading turned out to be an empty screen: the camera couldn't see that far. With fixes for all three, the scene runs at 82 fps on the laptop's graphics card. On its built-in graphics chip, which Chrome uses unless told otherwise, it manages 12, and the notes say so. The game itself now holds 67 fps even on that chip.

- **2026-09-30: the scorecard.** M7's last session published the comparison against Three.js, including where Twe loses. On average Twe's pictures are now closer to the path-traced truth than Three.js's, or any other engine in the Khronos table. But that lead depends on two effects the Three.js setup doesn't use; switched off, Twe falls behind. Scene by scene it loses 6 of 12. The stress test is sobering too: Three.js, written the way its authors would write it, runs the same 100,000-block, 500-light, million-particle scene three times faster. Twe spends its frame in the interpreter moving lights one by one, while Three.js leaves it all to the graphics card. So the milestone isn't marked closed. The notes list what would close it and leave the call to the maintainer. It was a good week for measuring, if not for bragging.

- **2026-09-30: better than Three.js, measured.** The maintainer's answer to the scorecard was "close it properly." Two follow-ups did. The picture work went scene by scene through the worst errors and found six real bugs: surfaces that reflected light twice over, normal maps tilted upside down in one direction, glass drawn so its far side showed through as a mirror. With those fixed, Twe beats Three.js on all 12 scenes. The speed work began with a surprise: the first comparison had drawn Twe's canvas a third larger than Three.js's. At equal size, the gap came from things Twe did every frame that it only needed to do once. It ticked 100,000 blocks that had no code, rebuilt 100,000 draws that hadn't changed, and ran occlusion culling in a scene where nothing hides anything. Now Twe runs the stress scene faster than Three.js on both graphics chips. On the built-in chip neither engine reaches 60 fps, and the closeout says so. M7 is closed.

- **2026-10-01: putting the AI claim on trial.** From the start, Twe has claimed to be easier for language models to write than general-purpose languages: a predictable grammar, a checker that says what to fix, a cheat sheet for the model. That claim had never been measured. Milestone M5 measures it, and its rules were written before any result: tasks graded by what the program *does* when keys are pressed, the same tasks in Python as a baseline, and a kill line. If Twe doesn't beat Python, the project stops making the claim. The first session built the plumbing: one way to talk to any model, which reports what each answer cost, and one way for the model to edit a file.

- **2026-10-01: one engine, and thirteen blank screens.** Twe still had two engines: the new graphics kernel for 3D, and an older library, macroquad, for 2D. Milestone M6 retires the old one. Before changing anything, the first session made every 2D example save a screenshot at fixed moments, as a reference for the new renderer to match. The screenshots turned up an embarrassment. Thirteen of the 2D examples showed a black window, including the button and widget demos and the main 2D game, `survive_beta`. Twelve of them had been blank since June, when the old bytecode engine stopped being the default: the remaining engine never ran a program's top-level `on render():`. `survive_beta` moved its camera twice, so everything landed off screen. All thirteen are fixed. Nobody had noticed because no test looked at the pictures, and now one does. The session's real work is invisible: every 2D drawing call now writes a command to a list instead of drawing, which is what lets one renderer draw everything.

- **2026-10-02: the new renderer passes its first exam.** Twe's graphics kernel learned to draw 2D: shapes, text, images and the 2D camera. The goal was a picture you couldn't tell apart from the old engine's, and the reference screenshots from the day before made that measurable. Most of the work was copying the old engine's habits, quirks included. Its circles have 20 sides. Its outlined rectangles come out half as thick as requested. And it rounds every colour down, which explained why three backgrounds were off by one shade. With those copied, 31 of the 37 example games render on the new kernel almost pixel for pixel; what's left is faint text-edge smoothing. The other six use buttons and sliders, which come later. A side effect: 3D games can now draw circles, lines and images over the scene, where before they could draw only text and rectangles.

- **2026-10-02: `twec play` changes engines.** The command people use to play a 2D Twe game now runs on Twe's own graphics kernel instead of the old library. The window can be resized now, with the game scaled to fit and black bars at the sides, and text stays sharp on high-resolution screens. Every one of the 74 reference screenshots, taken through the real window, matches the old engine to within a fraction of a shade, apart from faint text edges. Buttons and sliders came along early, so no game lost its menus in between. One bug was caught before it shipped: a game paused into a menu would have lost the "Resume" click when a recorded play session was replayed. A test now plays a recorded escape-pause-resume sequence and checks that the game picks up where it left off.

- **2026-10-04: 2D games reach the browser on the new engine.** Playing a Twe game in a web browser used to mean a second, separate build: the whole runtime recompiled as a macroquad game. That is gone. The browser now runs the same engine kernel as everything else, and `twec build --target web` ships a 2D game the same way it already shipped a 3D one. The page figures out which kind of game it is on its own — if the first frame draws a cube or a mesh it is 3D, otherwise it is 2D — so there is one build command for both. The live browser check waits for a session with the browser tools connected; the native window and the headless pixel tests already prove the 2D picture.

- **2026-10-04: touch works on the real engine now.** The last pieces of the 2D toolkit — buttons, effects, lighting, tilemaps, panels — already drew through the new renderer. The one thing still tied to the old library was touch input, which only worked while the old 2D engine was running. Touch now flows through the same shared channel as keyboard and mouse: the window (desktop or browser) reports each finger, and the game's `touch` and virtual-joystick code reads it, whichever engine is drawing. A mobile demo that was dead on the new desktop player now shows its on-screen stick and finger count again.

- **2026-10-04: one engine.** For most of its life Twe had two engines bolted together: a borrowed 2D library and its own 3D renderer. This was the day the borrowed one came out. Everything a game draws — 2D or 3D, in a window or a browser tab — now goes through Twe's own graphics kernel. The 2D launcher file shrank from about 1,260 lines to 240. Sound, images, fonts and colours all moved off the old library onto the engine's own paths. And `twec build`, which could only package 2D games into a runnable program before, now packages 3D ones too: it reads the game, notices whether it draws in 3D, and launches the right renderer. With this, the year's whole plan — from the first browser frame to beating Three.js on picture quality to merging the two engines — is complete. One kernel draws it all.

- **2026-10-08: physics crosses into the browser.** The one honest hole left in "the best way to build a *browser* 3D game" was that browser games had no physics at all. The physics engine (rapier) had been wired in as native-only since the early 3D work, and the M11 reference game guarded its swinging rope bridge behind a "not in the browser" check, showing a apology note on the web instead. It turned out the wall wasn't real: rapier is plain Rust and compiles to run in the browser as-is — the native-only label was an old shortcut, not a limitation. The fix was small and structural: let the physics code build for the web, register the `physics.*` commands there, and move the once-per-tick physics step into the single update path that every version of the game already runs through — desktop, browser and the automated soak test alike. Now the rope bridge sways in a browser tab the same way it does on the desktop, from the same code. The step costs nothing when a game has no physics in it, so nothing else got slower. (A live on-screen run in the browser is still the maintainer's to record on real graphics hardware.)

- **2026-10-08: locomotion that blends instead of switching.** The action demo chose its walk animation by thresholds: below a speed it played "idle", past another it switched to "walk", then "run", each switch smoothed by a short crossfade. That fights itself — the threshold flips while the crossfade is still catching up. The fix is a proper *blend space*: give it the clips and the speeds they belong to (idle at 0, walk at 3.2, run at 6.5) and the current speed, and it blends the two nearest clips by how far between them you are, continuously, on one shared clock so the feet of the walk and run cycles stay in step. The demo's locomotion is now a single line. And it cost the renderer nothing: a 1-D blend is always a blend of just two clips, which is exactly the two-clip blend the animation system already knew how to draw — the same reuse trick that let shape-key animation ship earlier without touching a shader. (A fuller *animation state machine* — named states with transition rules — is noted as the next step when a game needs it.)

- **2026-10-08: breaking up the biggest file.** The standard library — every built-in command the language ships, from drawing to sound to physics — lived in one ~13,000-line source file. It worked, but it was the single hardest thing in the project for a newcomer (human or AI) to work in: the file was larger than many AI models can hold in view at once. The first slice came out today: the physics commands moved into their own file, and a clean recipe was established for moving the rest family by family without changing any behaviour. A quiet kind of progress — no new feature, but the thing that makes every future feature cheaper to add and safer to touch.

- **2026-10-08: the same game, built twice.** The whole project rests on a claim — that Twe is a better way to build a browser 3D game than the usual tools. Today that got its first measured test, on the human-authoring side: the reference action game was rebuilt, faithfully, in Three.js (the most popular way to do 3D on the web), and the two were put side by side. Same game, same physics engine under the hood, both actually running — the Three.js version was checked in a real headless Chrome and loaded its whole scene with no errors. The numbers: the Twe game is 229 lines in one file with no dependencies and a one-command build; the Three.js version is about twice the code across several files, needs thirteen downloaded packages and a build toolchain, and ships a 2.8 MB bundle. The gaps land exactly where Twe's principles aim — a locomotion blend is one line versus a page of hand-weighting; a procedural material is a short typed block versus hand-patched shader strings. The honest half of the finding is written down too: Three.js still wins, and not closely, on everything ecosystem — libraries, tools, years of answered questions, and an escape hatch for whatever the neat abstraction can't express. And the other half of the proof — whether an *AI* builds the game better in Twe — is still waiting on a paid benchmark run that hasn't happened. So the claim is now partly earned with real numbers, and honestly bounded.

- **2026-10-08: compressed textures load without unpacking them.** Game textures are often shipped in a GPU-friendly compressed form (the "BC" family) inside a `.ktx2` file — the graphics card can read that form directly, which saves four to eight times the memory. Until today Twe always unpacked such textures to plain pixels first, throwing that saving away. Now, on a desktop graphics card that supports it, a BC `.ktx2` goes straight to the card still compressed, no unpacking. It was checked on this machine's real GPU: a compressed texture was uploaded and the driver accepted it with no complaint. Where the hardware can't do it (most browsers today), the engine says so and points at the build-time converter instead of failing. The parser that reads the file is tiny and pure, so it still builds for every target.

- **2026-11-03: getting the engine ready for a battle royale.** The next goal is a real game, not a demo: *Lanternfall*, an original top-down 3D voxel battle royale for the browser, with an airship drop, looting, guns, a shrinking zone, and forty AI rivals on a night island lit by lanterns. Planning it against the engine turned up six things such a game needs that Twe couldn't do yet, so the first day went into adding them, one tested piece at a time:
  - **The camera can answer "where is this on screen?" and "what is the mouse pointing at?"** That is what you need for name tags over heads, damage numbers and mouse aiming. The answer comes from the exact maths the renderer draws with, so a tag lands on the pixel the character is drawn at. The on-screen interface also stopped stretching on widescreen windows.
  - **Multi-file games now ship.** A game split across several files used to run on the author's machine and then break once built for the browser or as an `.exe`. Now every file goes into the build.
  - **Shapes can tilt, stretch and glow.** That gives thin glowing bullet tracers pointed along the shot, tumbling debris, and a white flash when a character is hit.
  - **Every character animates on its own.** Before, forty bots sharing one model all moved in perfect lockstep, which is what makes a crowd look fake. Now each has its own clip and clock, and the graphics card still draws them all in one go, for about a quarter of a millisecond per frame.
  - **Game feel works in 3D.** Floating damage numbers, screen shake, and the tiny freeze on a big hit had only ever worked in 2D games. Two hidden bugs turned up along the way and were fixed: the screen shake was quietly changing the game's random numbers depending on the monitor's refresh rate, and 3D physics kept running while the game was paused.
  - **A night sky.** The background colour can finally be set.

  Each piece was checked in a real headless Chrome, not just in tests: two heroes sharing one model, one mid-swing and one idle, with a glowing tracer between them and their names floating overhead.

- **2026-11-03: Lanternfall, a whole game.** On top of those engine pieces the game itself was built in nine steps, each one playable. In order:
  - an island at night with five named places;
  - a hero you steer with the keyboard and aim with the mouse;
  - six weapons with rarities, shields and a meteor-call ability;
  - 31 computer rivals that loot, roam, fight, heal and have names;
  - the full round: everyone leaps from a lantern-lit airship and glides down, chests spill loot, a violet mist closes the island in five phases, and the last one standing wins;
  - the look: a computed night sky, dressed places, foam on the shore, fireflies;
  - game feel: guns in hands, hit flashes and markers, death bursts, a slow-motion final moment;
  - a front end: title, pause, settings with key rebinding, a results screen that remembers your best, and sound.

  There is no downloaded art. The 34 models, the sky and all 32 sounds (including two music layers that shift from calm to tense as the mist closes) are generated by code in the repository.

  When the player said it felt laggy, the answer came from measuring, not guessing, and it turned out to be three separate problems:
  - The little "freeze on a big hit" effect fired for every fight on the island, so the whole game hitched whenever two far-away rivals traded blows. It now happens only for your own hits.
  - On a laptop's built-in graphics chip in Chrome, the soft shadows alone took a third of each frame. The lower quality levels now draw a cheaper shadow, which roughly doubled the frame rate there.
  - The physics engine was rebuilding its whole map of the island dozens of times a second, when once per change is enough.

  The game was then left to play itself for long unattended sessions, natively and in the browser's WebAssembly engine, to check that nothing leaks or crashes over hours of play.

- **2026-11-04: taking an outside critique seriously.** Another AI model, shown one screenshot of a 40-line 2D sound demo, wrote a critique of Twe against Three.js. Most of it described a 2D Twe that no longer existed: Twe already had a declarative 3D scene, a WebGPU and WebAssembly backend, and shader compilation. Checked against the code, three points still held, and all three were fixed that day:
  - **Colours and positions are no longer interchangeable.** Both were bare lists of numbers, so adding a colour to a position, or tinting a model with a position, silently drew nonsense. Now a value made by `vec3` knows it is a position and one from `color.*` knows it is a colour. Mixing them is an error that says which is which, and `twec verify` reports the cases it can prove before the game runs. Plain number lists still work as either, so no existing program broke; the checker was run over every example to prove it.
  - **Music knows whether it is playing.** Scripts used to keep their own "is the music on?" flag next to the audio engine's. The language now tracks it, and the answer comes from the game's own record rather than the sound card, so replays stay exact.
  - **Things can be attached to other things.** A gun in a hand, a hat on a head: `attach: owner` draws one entity in another's frame. Lanternfall's held guns had been doing that maths by hand, a frame late; now they ride their owner exactly.

- **2026-11-21: teaching other people's AI agents to write Twe.** A public collection of "agent skills" had appeared: small guide files that coding assistants load when a task matches, 79 of them for twelve game engines, three for Three.js. Twe got its own three (writing code, 3D, shipping), in the same format. Each skill has to list the traps people actually fall into, and every trap was tested against the real tools rather than written from memory. That testing mattered more than the skills:
  - Five common mistakes from other languages passed Twe's checker and failed only when the game ran, or ran wrongly with no error at all, such as `if count:` (always true in Twe, because only `false` is false). The checker now catches all five, and it reports only what it can prove, so it is never wrong about a working program.
  - Run over every program in the repository, the new check found a real bug on its first pass: the 3D reference game used in the Three.js comparison had never drawn its score or its rope bridge, because one line of on-screen text failed every frame. Fixing it uncovered a second bug: 3D shapes refused colours written as three numbers, though everything else accepted them.
  - The list of built-in functions had been advertising the animation functions under the wrong names since May, and two game projects had build settings that were silently ignored. Both are fixed, and unknown settings now produce a warning.
  - The skills are tested like code: every example in them must pass the checker, and every built-in function they mention must exist.


## Themes worth telling

- **The examples are the spec.** Features ship only when a real program needs them. `look:` exists because the 5,000-enemy benchmark showed per-entity drawing code was the single biggest browser cost.
- **Measure, then decide.** Several planned designs changed when measurements disagreed: the bytecode VM (deleted), columnar entity storage (deferred), and "the renderer must be the bottleneck" (it used 0.4 ms of a frame).
- **Honesty in the record.** Every milestone ends with a closeout note that lists what *didn't* ship. The Act III audit is part of the story, not hidden from it.
- **Built for humans and language models alike.**
  - An LL(1) grammar, exported as GBNF for constrained decoding.
  - Structured JSON diagnostics with machine-applicable fixes.
  - An MCP server.
  - A measured benchmark of LLM authoring (planned, web3d-M5) that includes a kill line: if it doesn't beat a Python baseline, stop claiming it as an advantage.
- **An AI pair-programmer on a real language project.** The work was done in sessions with Claude, with the human setting direction and making the design calls: pivot, SoA versus interpreter-first, scaffolding policy.
