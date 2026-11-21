//! Phase 13 session 7: verified-mode diagnostics for LLM authorship.
//!
//! Surface and contract:
//!
//! * `# verified` (or `#! verified`, shebang-friendly) on one of
//!   the first ten non-blank lines of a file activates Tier 3
//!   reporting. The file is checked in strict mode (with the
//!   session 5 / session 6 record + lax-narrowing rescues), and the
//!   resulting diagnostics are formatted as a single JSON
//!   document — the LLM-self-correction contract documented in
//!   `docs/02-type-system.md` §"Tier 3: Verified".
//!
//! * `verify_program(source) -> VerifyReport` runs the pipeline
//!   end-to-end on already-loaded text. Callers who need a
//!   filename in the report (the CLI session 8 will) supply one
//!   via `verify_program_with_path`.
//!
//! * `VerifyReport::to_json()` emits the canonical document. The
//!   JSON shape is versioned through `tool` + `version` fields so
//!   downstream tools can reject unfamiliar payloads cleanly.
//!
//! Verified mode does not introduce new type-system rules; it is
//! a *reporting* layer over the same strict-lax inferer. An LLM
//! sitting in a self-correction loop can read the JSON, edit the
//! file, and re-run `twec verify` — the rules are stable across
//! the loop because the underlying inferer is.

use crate::ast::{DeclMember, Deprecation, Expr, StateMember, Stmt};
use crate::infer;
use crate::lexer;
use crate::parser;

/// Detect a `# verified` opt-in directive in `source`. Mirrors
/// `infer::detect_strict` — same comment-form, same first-ten-lines
/// rule, no shadowing of the identifier `verified`.
pub fn detect_verified(source: &str) -> bool {
    let needles = ["# verified", "#! verified", "#verified", "#!verified"];
    for line in source.lines().take(10) {
        let trimmed = line.trim();
        if needles.contains(&trimmed) {
            return true;
        }
    }
    false
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct VerifyDiagnostic {
    pub kind: String,
    pub severity: Severity,
    pub line: u32,
    pub col: u32,
    pub message: String,
    pub help: Option<String>,
    /// Phase 33 session 2: structured machine-applicable fix.
    /// When populated (high-confidence diagnostics like `did_you_mean`
    /// rename or annotation insertion), an LLM consuming the JSON v2
    /// output can apply the edits without re-parsing free-text help.
    /// `None` for diagnostics where no obvious single fix exists.
    pub fix: Option<Fix>,
}

/// Phase 33 session 2: a machine-applicable fix attached to a
/// diagnostic. One fix may apply multiple non-overlapping edits to
/// the same source file. `rationale` is a short human-readable
/// explanation — useful when the consumer wants to surface the fix
/// to a developer before applying it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Fix {
    pub edits: Vec<Edit>,
    pub rationale: String,
}

/// Phase 33 session 2: one byte-anchored replacement on a source
/// file. Coordinates are 1-based line + column (matching the rest
/// of the diagnostic surface). `len` is the byte length of the
/// span the edit replaces; an insertion uses `len: 0`. `replace` is
/// the new text — may contain newlines.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Edit {
    pub line: u32,
    pub col: u32,
    pub len: u32,
    pub replace: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Severity {
    Error,
    Warning,
}

impl Severity {
    fn as_str(self) -> &'static str {
        match self {
            Severity::Error => "error",
            Severity::Warning => "warning",
        }
    }
}

/// One run of the verifier. Includes the diagnostics, a summary
/// count, and the metadata an LLM needs to anchor edits (the file
/// path and which mode produced the report).
#[derive(Debug, Clone)]
pub struct VerifyReport {
    pub file: Option<String>,
    pub strict: bool,
    pub verified: bool,
    pub diagnostics: Vec<VerifyDiagnostic>,
}

impl VerifyReport {
    pub fn errors(&self) -> usize {
        self.diagnostics
            .iter()
            .filter(|d| d.severity == Severity::Error)
            .count()
    }

    pub fn warnings(&self) -> usize {
        self.diagnostics
            .iter()
            .filter(|d| d.severity == Severity::Warning)
            .count()
    }

    pub fn ok(&self) -> bool {
        self.errors() == 0
    }

    /// Emit the canonical JSON document. Format is hand-rolled (no
    /// serde dep): keys are stable, strings are JSON-escaped, the
    /// shape is documented in `docs/02-type-system.md` §"Tier 3".
    /// Versioned via `tool` + `version` so consumers can negotiate
    /// cleanly.
    ///
    /// **Schema v2 (Phase 33 session 2)** adds the `fix` field on
    /// each diagnostic. v1 consumers continue to work because every
    /// v1 field is preserved; v2-aware consumers pick up the new
    /// machine-applicable patches. Bump to v3 only when removing or
    /// reshaping an existing field.
    pub fn to_json(&self) -> String {
        let mut s = String::with_capacity(256 + self.diagnostics.len() * 192);
        s.push('{');
        s.push_str("\"tool\":\"twec-verify\",\"version\":2");
        s.push_str(",\"file\":");
        match &self.file {
            Some(f) => write_str_value(&mut s, f),
            None => s.push_str("null"),
        }
        s.push_str(",\"strict\":");
        s.push_str(if self.strict { "true" } else { "false" });
        s.push_str(",\"verified\":");
        s.push_str(if self.verified { "true" } else { "false" });
        s.push_str(",\"summary\":{\"errors\":");
        s.push_str(&self.errors().to_string());
        s.push_str(",\"warnings\":");
        s.push_str(&self.warnings().to_string());
        s.push_str("},\"diagnostics\":[");
        for (i, d) in self.diagnostics.iter().enumerate() {
            if i > 0 {
                s.push(',');
            }
            s.push('{');
            s.push_str("\"kind\":");
            write_str_value(&mut s, &d.kind);
            s.push_str(",\"severity\":");
            write_str_value(&mut s, d.severity.as_str());
            s.push_str(",\"line\":");
            s.push_str(&d.line.to_string());
            s.push_str(",\"col\":");
            s.push_str(&d.col.to_string());
            s.push_str(",\"message\":");
            write_str_value(&mut s, &d.message);
            s.push_str(",\"help\":");
            match &d.help {
                Some(h) => write_str_value(&mut s, h),
                None => s.push_str("null"),
            }
            s.push_str(",\"fix\":");
            match &d.fix {
                Some(f) => write_fix(&mut s, f),
                None => s.push_str("null"),
            }
            s.push('}');
        }
        s.push_str("]}");
        s
    }
}

/// Phase 33 session 2: serialize a `Fix` as JSON. Stable key order
/// (`rationale`, `edits`) so byte-for-byte snapshot tests don't
/// drift on hash-map iteration.
fn write_fix(s: &mut String, fix: &Fix) {
    s.push('{');
    s.push_str("\"rationale\":");
    write_str_value(s, &fix.rationale);
    s.push_str(",\"edits\":[");
    for (i, e) in fix.edits.iter().enumerate() {
        if i > 0 {
            s.push(',');
        }
        s.push('{');
        s.push_str("\"line\":");
        s.push_str(&e.line.to_string());
        s.push_str(",\"col\":");
        s.push_str(&e.col.to_string());
        s.push_str(",\"len\":");
        s.push_str(&e.len.to_string());
        s.push_str(",\"replace\":");
        write_str_value(s, &e.replace);
        s.push('}');
    }
    s.push_str("]}");
}

/// Phase 13 session 10: caller-tunable verify options. `warn_deprecated`
/// scans the program for use sites of `@deprecated` symbols and
/// emits a `deprecation` warning per reference.
#[derive(Clone, Debug, Default)]
pub struct VerifyOptions {
    pub warn_deprecated: bool,
}

/// Run lex + parse + strict-lax inference on `source`. Errors at
/// any stage become diagnostics in the report. The `file` field is
/// populated from the optional `path` argument; pass `None` for
/// stdin / playground / tests.
pub fn verify_program_with_path(source: &str, path: Option<&str>) -> VerifyReport {
    verify_program_with_options(source, path, &VerifyOptions::default())
}

/// Variant of `verify_program_with_path` that consumes a
/// `VerifyOptions`. Phase 13 session 10.
pub fn verify_program_with_options(
    source: &str,
    path: Option<&str>,
    options: &VerifyOptions,
) -> VerifyReport {
    let strict = infer::detect_strict(source) || detect_verified(source);
    let verified = detect_verified(source);
    let file = path.map(|p| p.to_string());

    let tokens = match lexer::lex(source) {
        Ok(t) => t,
        Err(e) => {
            return VerifyReport {
                file,
                strict,
                verified,
                diagnostics: vec![VerifyDiagnostic {
                    kind: "lex-error".to_string(),
                    severity: Severity::Error,
                    line: e.line,
                    col: e.col,
                    message: e.message,
                    help: e.help,
                    fix: None,
                }],
            };
        }
    };
    let program = match parser::parse(&tokens) {
        Ok(p) => p,
        Err(e) => {
            return VerifyReport {
                file,
                strict,
                verified,
                diagnostics: vec![VerifyDiagnostic {
                    kind: "parse-error".to_string(),
                    severity: Severity::Error,
                    line: e.line,
                    col: e.col,
                    message: e.message,
                    help: e.help,
                    fix: None,
                }],
            };
        }
    };
    let (_bindings, errors) = infer::infer_program_strict(&program, strict);
    let mut diagnostics: Vec<VerifyDiagnostic> = errors
        .into_iter()
        .map(|e| {
            let kind = classify_kind(&e.message);
            // Phase 33 session 2: synthesize a structured fix for
            // high-confidence diagnostic kinds. Currently:
            // - `did-you-mean` rename (replace bad ident with the
            //   suggested name at the diagnostic's line/col).
            //
            // Conservative by default: only emit a fix when the
            // suggestion is parseable from `help` and the bad
            // identifier is recoverable from `message` so we know
            // the byte-length to replace. Other kinds get `fix: None`
            // and rely on `help` until a follow-on session adds them.
            let fix = synthesize_fix(&kind, &e.message, e.help.as_deref(), e.line, e.col);
            VerifyDiagnostic {
                kind,
                severity: Severity::Error,
                line: e.line,
                col: e.col,
                message: e.message,
                help: e.help,
                fix,
            }
        })
        .collect();
    if options.warn_deprecated {
        let mut deprecation_warnings = collect_deprecated_uses(&program);
        diagnostics.append(&mut deprecation_warnings);
    }
    // web3d-M1: lexical scope errors. `twec run` rejects these before
    // executing, so verify must report them too — otherwise an LLM gets
    // a clean verify for a program that won't run. Deduplicated against
    // what inference already reported at the same position.
    for d in collect_scope_issues(&program) {
        if !diagnostics
            .iter()
            .any(|x| x.line == d.line && x.col == d.col)
        {
            diagnostics.push(d);
        }
    }
    // Phase 33 session 9: collect typed-hole warnings unconditionally.
    // Holes are an authoring affordance — verify always reports them
    // so the LLM (or human) sees what's left to fill in. The warning
    // does not gate exit code; `report.ok()` only counts errors.
    let mut hole_warnings = collect_holes(&program);
    diagnostics.append(&mut hole_warnings);
    // web3d-M3: `look:` keys are checked at class definition when the
    // program runs; report the same problems statically.
    diagnostics.append(&mut collect_look_issues(&program));
    // 2026-11-04: a vector used as a colour (or the reverse) is a
    // run-time error; report the cases that are certain (docs/06 §2.5.7).
    diagnostics.extend(
        crate::kind_check::check_program(&program)
            .into_iter()
            .map(|k| VerifyDiagnostic {
                kind: k.kind.to_string(),
                severity: Severity::Error,
                line: k.line,
                col: k.col,
                message: k.message,
                help: Some(k.help),
                fix: None,
            }),
    );
    // 2026-11-21: habits from other languages it can prove — builtin
    // calls whose arguments can't bind, conditions that can't be false,
    // `+` between a string and a non-string (`habit_check` module docs).
    for h in crate::habit_check::check_program(&program) {
        if diagnostics
            .iter()
            .any(|x| x.line == h.line && x.col == h.col)
        {
            continue;
        }
        diagnostics.push(VerifyDiagnostic {
            kind: h.kind.to_string(),
            severity: if h.is_warning {
                Severity::Warning
            } else {
                Severity::Error
            },
            line: h.line,
            col: h.col,
            message: h.message,
            help: Some(h.help),
            fix: None,
        });
    }
    // web3d-M5: `return` outside a function or method body fails when
    // it runs; report it before (the benchmark's pilot hit it).
    diagnostics.append(&mut collect_misplaced_returns(&program));
    // web3d-M5: a second top-level `on update` / `on render` silently
    // replaces the first (the env keeps one of each), so the first
    // never runs. The benchmark's second pilot lost a debugging run to it.
    let mut seen_update = false;
    let mut seen_render = false;
    for stmt in &program.stmts {
        let (seen, name, line, col) = match stmt {
            Stmt::OnUpdate { line, col, .. } => (&mut seen_update, "update(dt)", *line, *col),
            Stmt::OnRender { line, col, .. } => (&mut seen_render, "render()", *line, *col),
            _ => continue,
        };
        if *seen {
            diagnostics.push(VerifyDiagnostic {
                kind: "duplicate-handler".to_string(),
                severity: Severity::Error,
                line,
                col,
                message: format!(
                    "a second top-level `on {name}` replaces the first, which then never runs"
                ),
                help: Some(format!("put both bodies in one `on {name}:` handler")),
                fix: None,
            });
        }
        *seen = true;
    }
    // web3d-M7: `visual` blocks are checked (GPU-safe subset, method
    // set, `material(...)` outputs, types through the WGSL codegen)
    // when a look first uses them; report the same problems statically.
    diagnostics.extend(
        crate::visual_check::check_program(&program)
            .into_iter()
            .map(|e| VerifyDiagnostic {
                kind: "visual-error".to_string(),
                severity: Severity::Error,
                line: e.line,
                col: e.col,
                message: e.message,
                help: e.help,
                fix: None,
            }),
    );
    // web3d-M7 session 16: a `particles` block the GPU can't run falls
    // back to the CPU interpreter, which is fine for a few hundred
    // particles and ruinous for a million. Say so, and why.
    for stmt in &program.stmts {
        if let Stmt::Decl {
            kind: crate::ast::DeclKind::Particles,
            name,
            members,
            line,
            col,
            ..
        } = stmt
        {
            if let Err(why) = crate::particles_wgsl::compile(name, members) {
                diagnostics.push(VerifyDiagnostic {
                    kind: "particles-cpu".to_string(),
                    severity: Severity::Warning,
                    line: *line,
                    col: *col,
                    message: format!("particles `{name}` will run on the CPU, not the GPU: {why}"),
                    help: Some(
                        "fine for a few hundred particles; for thousands, keep the bodies to what the GPU runs (docs/06 §4.10)"
                            .to_string(),
                    ),
                    fix: None,
                });
            }
        }
    }
    diagnostics.sort_by_key(|d| (d.line, d.col));
    VerifyReport {
        file,
        strict,
        verified,
        diagnostics,
    }
}

/// web3d-M1: one Error diagnostic per lexical scope issue
/// (`crate::resolve`). Undefined names use the existing
/// `name-error.unknown` kind and carry a did-you-mean rename fix when a
/// close match exists; the rest are `scope-error.<kind>`.
fn collect_scope_issues(program: &crate::ast::Program) -> Vec<VerifyDiagnostic> {
    let known = crate::resolve::known_globals();
    let issues = crate::resolve::check(program, &known);
    if issues.is_empty() {
        return Vec::new();
    }
    // Candidates for did-you-mean: builtins plus the program's own
    // top-level names.
    let mut candidates: Vec<String> = known.into_iter().collect();
    for stmt in &program.stmts {
        match stmt {
            Stmt::Let { name, .. }
            | Stmt::FunctionDecl { name, .. }
            | Stmt::DialogueDecl { name, .. }
            | Stmt::Decl { name, .. } => candidates.push(name.clone()),
            _ => {}
        }
    }
    candidates.sort();
    issues
        .into_iter()
        .map(|i| {
            let err = crate::resolve::issue_error(&i);
            let habit = crate::resolve::habit_hint(&i.name);
            let (kind, help, fix) =
                if let (crate::resolve::IssueKind::Undeclared, Some((rep, h))) = (i.kind, habit) {
                    // A habit from another language (`len`, `True`, ...):
                    // its Twe spelling beats an edit-distance guess.
                    let fix = rep.map(|r| Fix {
                        rationale: format!("Twe spells `{}` as `{r}`", i.name),
                        edits: vec![Edit {
                            line: i.line,
                            col: i.col,
                            len: i.name.len() as u32,
                            replace: r.to_string(),
                        }],
                    });
                    ("name-error.unknown".to_string(), Some(h.to_string()), fix)
                } else if i.kind == crate::resolve::IssueKind::Undeclared {
                    match crate::value::did_you_mean(&i.name, candidates.iter()) {
                        Some(sug) => (
                            "name-error.unknown".to_string(),
                            Some(format!("did you mean `{sug}`?")),
                            Some(Fix {
                                rationale: format!(
                                    "rename `{}` to `{sug}` (suggested by did_you_mean)",
                                    i.name
                                ),
                                edits: vec![Edit {
                                    line: i.line,
                                    col: i.col,
                                    len: i.name.len() as u32,
                                    replace: sug.to_string(),
                                }],
                            }),
                        ),
                        None => ("name-error.unknown".to_string(), err.help, None),
                    }
                } else {
                    (format!("scope-error.{}", i.kind.as_str()), err.help, None)
                };
            VerifyDiagnostic {
                kind,
                severity: Severity::Error,
                line: i.line,
                col: i.col,
                message: err.message,
                help,
                fix,
            }
        })
        .collect()
}

/// web3d-M5: every `return` outside a function or method body. The
/// runtime rejects these when they run (`eval`, `call_depth == 0`):
/// top-level code, `on update` / `on render` / class-event handlers,
/// state bodies and their handlers, dialogues. A `return` reached only
/// in a rare branch used to pass verify and short runs alike.
fn collect_misplaced_returns(program: &crate::ast::Program) -> Vec<VerifyDiagnostic> {
    fn walk(stmts: &[Stmt], in_function: bool, out: &mut Vec<VerifyDiagnostic>) {
        for s in stmts {
            match s {
                Stmt::Return { line, col, .. } if !in_function => out.push(VerifyDiagnostic {
                    kind: "scope-error.return".to_string(),
                    severity: Severity::Error,
                    line: *line,
                    col: *col,
                    message: "`return` is only valid inside a function or method body".to_string(),
                    help: Some(
                        "an event handler or state body can't return: wrap the rest in an `if`, or move the body into a `function` and call it; in a state, `-> <state>` leaves it"
                            .to_string(),
                    ),
                    fix: None,
                }),
                Stmt::If { then_body, elifs, else_body, .. } => {
                    walk(then_body, in_function, out);
                    for (_, body) in elifs {
                        walk(body, in_function, out);
                    }
                    if let Some(body) = else_body {
                        walk(body, in_function, out);
                    }
                }
                Stmt::While { body, .. } | Stmt::For { body, .. } | Stmt::Then { body, .. } => {
                    walk(body, in_function, out)
                }
                Stmt::Choice { branches, .. } => {
                    for (_, body) in branches {
                        walk(body, in_function, out);
                    }
                }
                Stmt::FunctionDecl { body, .. } => walk(body, true, out),
                Stmt::OnUpdate { body, .. }
                | Stmt::OnRender { body, .. }
                | Stmt::OnClassEvent { body, .. }
                | Stmt::DialogueDecl { body, .. } => walk(body, false, out),
                Stmt::Decl { members, .. } => {
                    for m in members {
                        match m {
                            DeclMember::Method { body, .. } => walk(body, true, out),
                            DeclMember::State { members, .. } => {
                                for sm in members {
                                    match sm {
                                        StateMember::Stmt(s) => walk(std::slice::from_ref(s), false, out),
                                        StateMember::Every { body, .. }
                                        | StateMember::OnRender { body, .. }
                                        | StateMember::OnKeyPress { body, .. }
                                        | StateMember::OnUpdate { body, .. }
                                        | StateMember::OnPredicate { body, .. }
                                        | StateMember::OnEnter { body, .. }
                                        | StateMember::OnExit { body, .. } => walk(body, false, out),
                                    }
                                }
                            }
                            _ => {}
                        }
                    }
                }
                _ => {}
            }
        }
    }
    let mut out = Vec::new();
    walk(&program.stmts, false, &mut out);
    out
}

/// web3d-M3: problems in `look:` blocks — unknown keys (with a rename
/// fix when one key is close), keys from a later M3 stage, duplicates,
/// and a literal `mesh:` that is neither a shape nor a `.glb` path.
fn collect_look_issues(program: &crate::ast::Program) -> Vec<VerifyDiagnostic> {
    let mut out = Vec::new();
    let error = |kind: &str, line, col, message: String, help: String, fix| VerifyDiagnostic {
        kind: kind.to_string(),
        severity: Severity::Error,
        line,
        col,
        message,
        help: Some(help),
        fix,
    };
    for stmt in &program.stmts {
        let Stmt::Decl { members, .. } = stmt else {
            continue;
        };
        for m in members {
            let crate::ast::DeclMember::Look { keys, .. } = m else {
                continue;
            };
            let mut seen: Vec<&str> = Vec::new();
            for k in keys {
                if let Some((message, help)) = crate::ast::look_key_problem(&k.key) {
                    let fix = extract_did_you_mean(&help).map(|sug| Fix {
                        rationale: format!("rename look key `{}` to `{sug}`", k.key),
                        edits: vec![Edit {
                            line: k.line,
                            col: k.col,
                            len: k.key.len() as u32,
                            replace: sug,
                        }],
                    });
                    out.push(error(
                        "look-error.unknown-key",
                        k.line,
                        k.col,
                        message,
                        help,
                        fix,
                    ));
                    continue;
                }
                if seen.contains(&k.key.as_str()) {
                    out.push(error(
                        "look-error.duplicate",
                        k.line,
                        k.col,
                        format!("look key `{}` is set twice", k.key),
                        "keep one line per key".to_string(),
                        None,
                    ));
                    continue;
                }
                seen.push(&k.key);
                if let (true, Expr::Str { value, line, col }) = (k.key == "mesh", &k.value) {
                    if value != "cube" && value != "sphere" && !value.ends_with(".glb") {
                        out.push(error(
                            "look-error.mesh",
                            *line,
                            *col,
                            format!(
                                "look mesh must be \"cube\", \"sphere\" or a .glb path, got \"{value}\""
                            ),
                            "e.g. `mesh: \"cube\"` or `mesh: \"models/ship.glb\"`".to_string(),
                            None,
                        ));
                    }
                }
            }
        }
    }
    out
}

/// Phase 33 session 9: walk `program` and emit a Warning diagnostic
/// per `Expr::Hole`. Each holds the source location so the LLM can
/// locate it; the message includes the surrounding-context hint
/// "fill this with an expression of inferred type T" once the
/// inferer + verify integration land in a follow-on. For now the
/// hint is a constant — the bare presence-of-hole signal is the
/// useful contract.
fn collect_holes(program: &crate::ast::Program) -> Vec<VerifyDiagnostic> {
    let mut out = Vec::new();
    walk_holes_stmts(&program.stmts, &mut out);
    out
}

fn walk_holes_stmts(stmts: &[Stmt], out: &mut Vec<VerifyDiagnostic>) {
    for s in stmts {
        match s {
            Stmt::Let { value, .. } | Stmt::Assign { value, .. } => {
                walk_holes_expr(value, out);
            }
            Stmt::If {
                cond,
                then_body,
                elifs,
                else_body,
                ..
            } => {
                walk_holes_expr(cond, out);
                walk_holes_stmts(then_body, out);
                for (c, body) in elifs {
                    walk_holes_expr(c, out);
                    walk_holes_stmts(body, out);
                }
                if let Some(eb) = else_body {
                    walk_holes_stmts(eb, out);
                }
            }
            Stmt::While { cond, body, .. } => {
                walk_holes_expr(cond, out);
                walk_holes_stmts(body, out);
            }
            Stmt::For { iter, body, .. } => {
                walk_holes_expr(iter, out);
                walk_holes_stmts(body, out);
            }
            Stmt::Return { value: Some(v), .. } => walk_holes_expr(v, out),
            Stmt::Expr(e) => walk_holes_expr(e, out),
            Stmt::FunctionDecl { body, .. } => walk_holes_stmts(body, out),
            Stmt::OnUpdate { body, .. }
            | Stmt::OnRender { body, .. }
            | Stmt::OnClassEvent { body, .. } => walk_holes_stmts(body, out),
            // Long-tail statement kinds (Decl with members, Dialogue,
            // Spawn/Despawn, Wait, Transition, Import, Say/Choice,
            // Break/Continue) — leaving them out is the same trade-off
            // the deprecation walker made. Authors who need holes in
            // those positions will surface it; the visit set extends
            // in a follow-on.
            _ => {}
        }
    }
}

fn walk_holes_expr(e: &Expr, out: &mut Vec<VerifyDiagnostic>) {
    match e {
        Expr::Hole { line, col } => {
            out.push(VerifyDiagnostic {
                kind: "hole".to_string(),
                severity: Severity::Warning,
                line: *line,
                col: *col,
                message: "unfilled typed hole `???`".to_string(),
                help: Some(
                    "fill in this expression. Running the program will error at this location until the hole is filled."
                        .to_string(),
                ),
                fix: None,
            });
        }
        Expr::Spawn { at: Some(at), .. } => walk_holes_expr(at, out),
        Expr::Spawn { at: None, .. } => {}
        Expr::Call {
            callee,
            args,
            kwargs,
            ..
        } => {
            walk_holes_expr(callee, out);
            for a in args {
                walk_holes_expr(a, out);
            }
            for (_, e) in kwargs {
                walk_holes_expr(e, out);
            }
        }
        Expr::Field { object, .. } => walk_holes_expr(object, out),
        Expr::Index { object, index, .. } => {
            walk_holes_expr(object, out);
            walk_holes_expr(index, out);
        }
        Expr::Binary { left, right, .. } => {
            walk_holes_expr(left, out);
            walk_holes_expr(right, out);
        }
        Expr::Unary { operand, .. } => walk_holes_expr(operand, out),
        Expr::Tuple { elems, .. } | Expr::List { elems, .. } => {
            for e in elems {
                walk_holes_expr(e, out);
            }
        }
        Expr::Range { start, end, .. } => {
            walk_holes_expr(start, out);
            walk_holes_expr(end, out);
        }
        Expr::IfExpr {
            cond,
            then_expr,
            elifs,
            else_expr,
            ..
        } => {
            walk_holes_expr(cond, out);
            walk_holes_expr(then_expr, out);
            for (c, body) in elifs {
                walk_holes_expr(c, out);
                walk_holes_expr(body, out);
            }
            walk_holes_expr(else_expr, out);
        }
        // Leaves and Interp-with-source-string-exprs don't carry holes.
        _ => {}
    }
}

/// Phase 13 session 10: walk `program`, collect every top-level
/// `@deprecated` declaration's name + annotation info, then walk
/// again to find use sites of those names. Each use site becomes
/// a `Severity::Warning` diagnostic with a `deprecation` kind tag.
///
/// Use-site detection is *bare-name* matching today: an `Expr::Ident`
/// whose name is in the deprecated set produces a warning. Field
/// accesses on a deprecated module / class don't propagate — that's
/// a session-12-or-later refinement.
fn collect_deprecated_uses(program: &crate::ast::Program) -> Vec<VerifyDiagnostic> {
    let deprecated = collect_deprecated_decls(&program.stmts);
    if deprecated.is_empty() {
        return Vec::new();
    }
    let mut out = Vec::new();
    walk_for_uses(&program.stmts, &deprecated, &mut out);
    out
}

fn collect_deprecated_decls(stmts: &[Stmt]) -> std::collections::HashMap<String, Deprecation> {
    let mut m = std::collections::HashMap::new();
    for stmt in stmts {
        match stmt {
            Stmt::FunctionDecl {
                name,
                deprecation: Some(d),
                ..
            }
            | Stmt::Decl {
                name,
                deprecation: Some(d),
                ..
            } => {
                m.insert(name.clone(), d.clone());
            }
            _ => {}
        }
    }
    m
}

fn walk_for_uses(
    stmts: &[Stmt],
    deprecated: &std::collections::HashMap<String, Deprecation>,
    out: &mut Vec<VerifyDiagnostic>,
) {
    for stmt in stmts {
        match stmt {
            Stmt::Let { value, .. } => walk_expr(value, deprecated, out),
            Stmt::Assign { value, .. } => walk_expr(value, deprecated, out),
            Stmt::If {
                cond,
                then_body,
                elifs,
                else_body,
                ..
            } => {
                walk_expr(cond, deprecated, out);
                walk_for_uses(then_body, deprecated, out);
                for (c, body) in elifs {
                    walk_expr(c, deprecated, out);
                    walk_for_uses(body, deprecated, out);
                }
                if let Some(eb) = else_body {
                    walk_for_uses(eb, deprecated, out);
                }
            }
            Stmt::While { cond, body, .. } => {
                walk_expr(cond, deprecated, out);
                walk_for_uses(body, deprecated, out);
            }
            Stmt::For { iter, body, .. } => {
                walk_expr(iter, deprecated, out);
                walk_for_uses(body, deprecated, out);
            }
            Stmt::Return { value: Some(v), .. } => walk_expr(v, deprecated, out),
            Stmt::Expr(e) => walk_expr(e, deprecated, out),
            Stmt::FunctionDecl { body, .. } => {
                walk_for_uses(body, deprecated, out);
            }
            // `Spawn`, `Despawn`, `Wait`, `OnUpdate`, `OnRender`,
            // `Decl`, etc. carry expressions / blocks too. v0.7
            // session 10 ships the most-trafficked subset; the
            // long tail rides a follow-on if a real LLM-authored
            // codebase pressures it.
            _ => {}
        }
    }
}

fn walk_expr(
    expr: &Expr,
    deprecated: &std::collections::HashMap<String, Deprecation>,
    out: &mut Vec<VerifyDiagnostic>,
) {
    match expr {
        Expr::Ident {
            name, line, col, ..
        } => {
            if let Some(dep) = deprecated.get(name) {
                let since = dep
                    .since
                    .as_deref()
                    .map(|s| format!(" ({s})"))
                    .unwrap_or_default();
                out.push(VerifyDiagnostic {
                    kind: "deprecation".to_string(),
                    severity: Severity::Warning,
                    line: *line,
                    col: *col,
                    message: format!("`{name}` is deprecated{since}"),
                    help: Some(
                        "deprecated symbols still work in v0.7 but are scheduled for removal in v1.0; consult CHANGELOG for the replacement"
                            .to_string(),
                    ),
                    fix: None,
                });
            }
        }
        Expr::Spawn { at: Some(at), .. } => walk_expr(at, deprecated, out),
        Expr::Spawn { at: None, .. } => {}
        Expr::Call {
            callee,
            args,
            kwargs,
            ..
        } => {
            walk_expr(callee, deprecated, out);
            for a in args {
                walk_expr(a, deprecated, out);
            }
            for (_, e) in kwargs {
                walk_expr(e, deprecated, out);
            }
        }
        Expr::Field { object, .. } => walk_expr(object, deprecated, out),
        Expr::Index { object, index, .. } => {
            walk_expr(object, deprecated, out);
            walk_expr(index, deprecated, out);
        }
        Expr::Binary { left, right, .. } => {
            walk_expr(left, deprecated, out);
            walk_expr(right, deprecated, out);
        }
        Expr::Unary { operand, .. } => walk_expr(operand, deprecated, out),
        Expr::Tuple { elems, .. } => {
            for e in elems {
                walk_expr(e, deprecated, out);
            }
        }
        Expr::List { elems, .. } => {
            for e in elems {
                walk_expr(e, deprecated, out);
            }
        }
        Expr::ListComp {
            element,
            iterable,
            condition,
            ..
        } => {
            walk_expr(element, deprecated, out);
            walk_expr(iterable, deprecated, out);
            if let Some(c) = condition {
                walk_expr(c, deprecated, out);
            }
        }
        Expr::Range { start, end, .. } => {
            walk_expr(start, deprecated, out);
            walk_expr(end, deprecated, out);
        }
        Expr::Interp { exprs, .. } => {
            // Interp's exprs are stored as raw source strings,
            // not parsed Expr nodes — they're evaluated lazily.
            // A deprecated name inside `"hi {old_thing}"` would
            // need re-parsing per chunk, which is more work than
            // session 10 should swallow. The follow-on lands
            // when interp authors press it.
            let _ = exprs;
        }
        Expr::IfExpr {
            cond,
            then_expr,
            elifs,
            else_expr,
            ..
        } => {
            walk_expr(cond, deprecated, out);
            walk_expr(then_expr, deprecated, out);
            for (c, body) in elifs {
                walk_expr(c, deprecated, out);
                walk_expr(body, deprecated, out);
            }
            walk_expr(else_expr, deprecated, out);
        }
        // Leaves that can't reference an identifier.
        Expr::Str { .. }
        | Expr::Int { .. }
        | Expr::Float { .. }
        | Expr::Percent { .. }
        | Expr::Quantity { .. }
        | Expr::Bool { .. }
        | Expr::Hole { .. }
        | Expr::SelfRef { .. } => {}
    }
}

/// Convenience wrapper for callers that only have source text.
pub fn verify_program(source: &str) -> VerifyReport {
    verify_program_with_path(source, None)
}

/// Map a strict-mode error message to a stable, machine-readable
/// kind tag. The tags are public surface — LLMs will rule on them
/// — so changing one is a Tier-3 contract bump.
fn classify_kind(message: &str) -> String {
    if message.starts_with("call argument") {
        "type-error.call-argument".to_string()
    } else if message.starts_with("comparison") {
        "type-error.comparison".to_string()
    } else if message.starts_with("return") {
        "type-error.return".to_string()
    } else if message.starts_with("let annotation") {
        "type-error.let-annotation".to_string()
    } else if message.starts_with("param annotation") {
        "type-error.param-annotation".to_string()
    } else if message.starts_with("return annotation") {
        "type-error.return-annotation".to_string()
    } else if message.starts_with("field annotation") {
        "type-error.field-annotation".to_string()
    } else if message.starts_with("unknown name") {
        "name-error.unknown".to_string()
    } else {
        "type-error".to_string()
    }
}

/// Phase 33 session 2: derive a structured `Fix` from a high-confidence
/// diagnostic, when one is available. Returns `None` for diagnostics
/// where no obvious single edit applies.
///
/// The strategy is conservative — only emit a fix when both the
/// original text and the replacement text are recoverable from the
/// `(message, help)` pair *without parsing source*. The only kind
/// satisfying that today is `name-error.unknown` with a `did_you_mean`
/// suggestion: the `message` carries the bad name in backticks
/// (`unknown name \`{name}\``), and the `help` carries the suggestion
/// in the same form (`did you mean \`{suggestion}\`?`).
///
/// Future kinds (literal-replaceable type mismatches, missing
/// `return`, missing annotation insertion) ride follow-on sessions
/// — each requires a dedicated synthesizer because the original
/// span and the replacement aren't recoverable from text alone.
fn synthesize_fix(
    kind: &str,
    message: &str,
    help: Option<&str>,
    line: u32,
    col: u32,
) -> Option<Fix> {
    if kind != "name-error.unknown" {
        return None;
    }
    let bad = extract_backticked(message)?;
    let suggestion = extract_did_you_mean(help?)?;
    if bad == suggestion {
        return None;
    }
    let len = bad.len() as u32;
    Some(Fix {
        rationale: format!("rename `{bad}` to `{suggestion}` (suggested by did_you_mean)"),
        edits: vec![Edit {
            line,
            col,
            len,
            replace: suggestion,
        }],
    })
}

/// Pull the first backticked token out of a string. Used to recover
/// the bad identifier from messages like ``unknown name `foo` ``.
fn extract_backticked(s: &str) -> Option<String> {
    let start = s.find('`')? + 1;
    let rest = &s[start..];
    let end = rest.find('`')?;
    Some(rest[..end].to_string())
}

/// Pull the suggestion out of help text in the canonical
/// ``did you mean `bar`?`` shape. Returns `None` if `help` doesn't
/// match — defensive against future help re-wordings.
fn extract_did_you_mean(help: &str) -> Option<String> {
    let prefix = "did you mean `";
    let start = help.find(prefix)? + prefix.len();
    let rest = &help[start..];
    let end = rest.find('`')?;
    Some(rest[..end].to_string())
}

/// JSON-escape a string the way `to_json` needs. Hand-rolled to
/// avoid pulling serde just for this — verify is a hot enough
/// path that a small fixed encoder is the right call.
fn write_str_value(s: &mut String, value: &str) {
    s.push('"');
    for ch in value.chars() {
        match ch {
            '"' => s.push_str("\\\""),
            '\\' => s.push_str("\\\\"),
            '\n' => s.push_str("\\n"),
            '\r' => s.push_str("\\r"),
            '\t' => s.push_str("\\t"),
            ch if (ch as u32) < 0x20 => {
                s.push_str(&format!("\\u{:04x}", ch as u32));
            }
            ch => s.push(ch),
        }
    }
    s.push('"');
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn detects_verified_directive() {
        // First-line + within-first-ten-lines forms both activate.
        assert!(detect_verified("# verified\nlet x = 1\n"));
        assert!(detect_verified("#! verified\nlet x = 1\n"));
        assert!(detect_verified("#verified\nlet x = 1\n"));
        // Identifier `verified` is NOT a directive — it's a let
        // binding's name.
        assert!(!detect_verified("let verified = 1\n"));
    }

    #[test]
    fn directive_outside_first_ten_lines_does_not_activate() {
        // A `# verified` buried below ten lines (e.g. in a help
        // string formatted as a comment) doesn't accidentally flip
        // the mode. Mirrors `detect_strict`'s safety bound.
        let mut src = String::new();
        for _ in 0..12 {
            src.push_str("let x = 1\n");
        }
        src.push_str("# verified\n");
        assert!(!detect_verified(&src));
    }

    #[test]
    fn clean_program_returns_empty_diagnostics_in_verified_mode() {
        let report = verify_program("# verified\nlet x: int = 42\n");
        assert!(report.verified);
        assert!(report.strict);
        assert!(report.ok());
        assert_eq!(report.diagnostics.len(), 0);
    }

    #[test]
    fn type_mismatch_lands_as_one_diagnostic() {
        let report = verify_program("# verified\nlet x: int = \"hi\"\n");
        assert!(!report.ok());
        assert_eq!(report.errors(), 1);
        assert_eq!(report.diagnostics[0].kind, "type-error.let-annotation");
        assert_eq!(report.diagnostics[0].severity, Severity::Error);
    }

    #[test]
    fn unknown_name_lands_with_name_error_kind() {
        let report = verify_program("# verified\nlet x = totally_unknown + 1\n");
        assert_eq!(report.diagnostics[0].kind, "name-error.unknown");
    }

    #[test]
    fn parse_error_lands_with_parse_error_kind() {
        let report = verify_program("# verified\nlet = 1\n");
        assert_eq!(report.errors(), 1);
        assert_eq!(report.diagnostics[0].kind, "parse-error");
    }

    #[test]
    fn json_output_is_valid_for_clean_program() {
        let report = verify_program("# verified\nlet x: int = 42\n");
        let json = report.to_json();
        assert!(json.contains("\"tool\":\"twec-verify\""));
        // Phase 33 session 2: schema bumped to v2 (adds machine-applicable
        // `fix` field on each diagnostic; v1 fields preserved).
        assert!(json.contains("\"version\":2"));
        assert!(json.contains("\"verified\":true"));
        assert!(json.contains("\"strict\":true"));
        assert!(json.contains("\"summary\":{\"errors\":0,\"warnings\":0}"));
        assert!(json.contains("\"diagnostics\":[]"));
    }

    #[test]
    fn json_output_includes_diagnostic_fields() {
        let report = verify_program("# verified\nlet x: int = \"hi\"\n");
        let json = report.to_json();
        assert!(json.contains("\"kind\":\"type-error.let-annotation\""));
        assert!(json.contains("\"severity\":\"error\""));
        assert!(json.contains("\"line\":2"));
        assert!(json.contains("\"col\":"));
    }

    #[test]
    fn json_output_escapes_special_chars_in_messages() {
        // Force a message containing a quote by lex-erroring on a
        // weird input. The escape path is used by every diagnostic;
        // any source that produces backslashes / quotes / newlines
        // in the message must round-trip through JSON cleanly.
        let report = verify_program("\"unterminated\n");
        let json = report.to_json();
        // The escape sequences should not be raw backslashes /
        // newlines in the JSON output — that would invalidate it.
        assert!(!json.contains("\n\""), "message bled raw newline: {json}");
    }

    #[test]
    fn file_field_carries_through_when_supplied() {
        let report = verify_program_with_path("let x = 1\n", Some("path/to/file.twe"));
        assert_eq!(report.file.as_deref(), Some("path/to/file.twe"));
        let json = report.to_json();
        assert!(json.contains("\"file\":\"path/to/file.twe\""));
    }

    #[test]
    fn file_field_is_null_when_unsupplied() {
        let report = verify_program("let x = 1\n");
        assert!(report.file.is_none());
        let json = report.to_json();
        assert!(json.contains("\"file\":null"));
    }

    #[test]
    fn strict_directive_alone_activates_strict_but_not_verified() {
        let report = verify_program("# strict\nlet x: int = \"hi\"\n");
        assert!(report.strict);
        assert!(!report.verified);
        // Strict-only files still produce diagnostics — verified is
        // a strict superset, not an orthogonal mode.
        assert!(!report.ok());
    }

    // ----- Phase 13 session 10: --warn-deprecated. -----

    #[test]
    fn warn_deprecated_off_by_default() {
        // Without the option, a deprecated-symbol use produces no
        // warning. Strict-mode errors still surface; deprecation is
        // its own opt-in surface so dev-loop runs aren't loud.
        let src = "@deprecated(\"since v0.7\")\nfunction old(): return 1\nlet x = old()\n";
        let report = verify_program(src);
        assert!(report.ok());
        assert_eq!(report.warnings(), 0);
    }

    #[test]
    fn warn_deprecated_emits_one_warning_per_use_site() {
        let src = concat!(
            "@deprecated(\"since v0.7\")\n",
            "function old(): return 1\n",
            "let x = old()\n",
            "let y = old() + old()\n",
        );
        let opts = VerifyOptions {
            warn_deprecated: true,
        };
        let report = verify_program_with_options(src, None, &opts);
        // Three uses of `old`: one in let x, two in `old() + old()`.
        assert_eq!(
            report.warnings(),
            3,
            "expected 3 warnings, got {:?}",
            report.diagnostics
        );
        // Errors stay zero — clean program apart from deprecation.
        assert_eq!(report.errors(), 0);
        for d in &report.diagnostics {
            assert_eq!(d.kind, "deprecation");
            assert_eq!(d.severity, Severity::Warning);
            assert!(d.message.contains("`old` is deprecated"));
            assert!(d.message.contains("since v0.7"));
        }
    }

    #[test]
    fn warn_deprecated_reports_zero_when_no_uses() {
        let src = concat!(
            "@deprecated(\"since v0.7\")\n",
            "function old(): return 1\n",
            "let x = 1\n",
        );
        let opts = VerifyOptions {
            warn_deprecated: true,
        };
        let report = verify_program_with_options(src, None, &opts);
        assert_eq!(report.warnings(), 0);
    }

    #[test]
    fn warn_deprecated_handles_bare_annotation_without_since() {
        // No `since` argument → message omits the version footnote.
        let src = concat!(
            "@deprecated\n",
            "function old(): return 1\n",
            "let x = old()\n",
        );
        let opts = VerifyOptions {
            warn_deprecated: true,
        };
        let report = verify_program_with_options(src, None, &opts);
        assert_eq!(report.warnings(), 1);
        let msg = &report.diagnostics[0].message;
        assert!(msg.contains("`old` is deprecated"));
        assert!(
            !msg.contains('('),
            "bare @deprecated should not parenthesise an empty since: {msg}"
        );
    }

    #[test]
    fn warn_deprecated_diagnostics_sorted_by_position() {
        // Multiple use sites should report in source order so an
        // LLM consumer can apply edits left-to-right without
        // tracking offset shifts.
        let src = concat!(
            "@deprecated(\"since v0.7\")\n",
            "function a(): return 1\n",
            "@deprecated(\"since v0.7\")\n",
            "function b(): return 2\n",
            "let x = b()\n",
            "let y = a()\n",
        );
        let opts = VerifyOptions {
            warn_deprecated: true,
        };
        let report = verify_program_with_options(src, None, &opts);
        assert_eq!(report.warnings(), 2);
        assert!(report.diagnostics[0].line < report.diagnostics[1].line);
        assert!(report.diagnostics[0].message.contains("`b`"));
        assert!(report.diagnostics[1].message.contains("`a`"));
    }

    /// web3d-M5: `return` outside a function or method is reported
    /// (the runtime rejects it when it runs), and only there.
    #[test]
    fn return_is_only_allowed_in_functions_and_methods() {
        let kinds = |src: &str| -> Vec<(u32, String)> {
            verify_program(src)
                .diagnostics
                .into_iter()
                .map(|d| (d.line, d.kind))
                .collect()
        };
        let handler = "var dead = true\non update(dt):\n    if dead:\n        return\n";
        assert_eq!(kinds(handler), vec![(4, "scope-error.return".to_string())]);
        let state = "scene G:\n    var n = 0\n    initial: a\n    state a:\n        on update(dt):\n            while true:\n                return\n";
        assert_eq!(kinds(state), vec![(7, "scope-error.return".to_string())]);
        let fine = "function f(x):\n    if x > 1:\n        return 2\n    return 1\n\
                    entity E:\n    var pos = vec3(0, 0, 0)\n    function update(dt):\n        for i in 0..<3:\n            return\n\
                    on update(dt):\n    print(f(3))\n";
        assert!(kinds(fine).is_empty(), "{:?}", kinds(fine));
    }

    /// web3d-M5: a member a list doesn't have is reported when the
    /// value is known to be a list.
    #[test]
    fn unknown_list_members_are_reported() {
        let report = verify_program("var l = [1, 2]\nprint(l.len())\n");
        assert_eq!(report.errors(), 1);
        assert!(report.diagnostics[0]
            .message
            .contains("list has no field 'len'"));
        let fine = "var l = [1, 2]\nl.append(3)\nl.set(0, 5)\nprint(l.length)\nprint(l.contains(2))\nprint(2 in l)\n";
        assert!(
            verify_program(fine).ok(),
            "{}",
            verify_program(fine).to_json()
        );
    }

    /// web3d-M5: a second top-level `on update` would silently replace
    /// the first.
    #[test]
    fn a_second_top_level_handler_is_reported() {
        let report = verify_program(
            "var a = 0
on update(dt):
    a += 1
on update(dt):
    a += 2
",
        );
        assert_eq!(report.errors(), 1);
        assert_eq!(report.diagnostics[0].kind, "duplicate-handler");
        assert_eq!(report.diagnostics[0].line, 4);
        assert!(verify_program(
            "on update(dt):
    print(1)
on render():
    print(2)
"
        )
        .ok());
    }
}
