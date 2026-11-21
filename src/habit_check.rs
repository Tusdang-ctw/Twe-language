//! Habits from other languages, statically (2026-11-21).
//!
//! Writing the Twe agent skill (`skills/twe-core`) meant listing the
//! traps a model or a Python/Lua/GDScript programmer falls into. Three
//! of them passed `twec verify` and only failed (or misbehaved) when
//! the line ran; this pass reports the cases it can prove:
//!
//! - **a builtin called with the wrong arguments**: `random.int(0, 10)`
//!   (it takes one range). Checked with the exact rules the runtime
//!   binds arguments by (`eval::apply_call` / `bind_kwargs`), against
//!   the parameter names in the stdlib manifest. Builtins whose manifest
//!   entry has no parameters check their own arguments, so they're
//!   skipped.
//! - **a condition that can't be false**: `if count:`, `if xs:`,
//!   `while lives:`, `if not xs:`. Only `false` is false in Twe
//!   (`docs/06` §2.5.3), so a number, string, list or `nil` condition
//!   always passes; it's legal, so this is a warning.
//! - **`+` between a string and a non-string** (`"hp: " + hp`): Twe
//!   doesn't convert; interpolation is the one way.
//!
//! **No false positives**, as in `kind_check`: a type is only known for
//! an expression certain to have it. A name's type is known when every
//! value written to that name anywhere in the file — `let` / `var`,
//! entity and scene fields, `name = ...` and `x.name = ...` — has a
//! known type and they agree, and the name is never a parameter, loop
//! variable, function, class or import. Everything else is unknown and
//! produces nothing. `visual` / `particles` bodies are skipped (WGSL
//! semantics).

use std::collections::{HashMap, HashSet};

use crate::ast::{
    AssignOp, AssignTarget, BinOp, DeclKind, DeclMember, Expr, Program, StateMember, Stmt, UnOp,
};
use crate::kind_check::{each_expr_in_stmts, for_child_bodies};

/// One proven problem, as `twec verify` reports it.
#[derive(Debug, Clone, PartialEq)]
pub struct HabitIssue {
    /// `call-error.arguments`, `condition-always-true`,
    /// `condition-always-false` or `type-error.string-join`.
    pub kind: &'static str,
    /// Conditions are legal Twe, so they warn; the rest fail at run time.
    pub is_warning: bool,
    pub line: u32,
    pub col: u32,
    pub message: String,
    pub help: String,
}

/// Every proven problem in `program`, sorted by position.
pub fn check_program(program: &Program) -> Vec<HabitIssue> {
    let mut writes = Writes::default();
    writes.stmts(&program.stmts);
    // `spawn ... at p` writes `pos` from inside any expression; don't
    // try to follow it.
    writes.opaque("pos");
    each_expr_in_stmts(&program.stmts, &mut |e| {
        if let Expr::ListComp { var, .. } = e {
            writes.opaque.insert(var.clone());
        }
    });
    let mut c = Checker {
        writes,
        memo: HashMap::new(),
        assumed: HashMap::new(),
        params: None,
        out: Vec::new(),
    };
    c.conditions(&program.stmts);
    each_expr_in_stmts(&program.stmts, &mut |e| c.visit(e));
    let mut out = c.out;
    misplaced_waits(&program.stmts, &mut out);
    out.sort_by_key(|d| (d.line, d.col));
    out.dedup();
    out
}

/// The types this pass can be certain of. Ints and floats are one
/// `Num`: the checks here never need to tell them apart.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Ty {
    Bool,
    Num,
    Str,
    List,
    Tuple,
    Nil,
    Range,
    Entity,
    Percent,
    Quantity,
}

impl Ty {
    fn describe(self) -> &'static str {
        match self {
            Ty::Bool => "a bool",
            Ty::Num => "a number",
            Ty::Str => "a string",
            Ty::List => "a list",
            Ty::Tuple => "a tuple",
            Ty::Nil => "`nil`",
            Ty::Range => "a range",
            Ty::Entity => "an entity",
            Ty::Percent => "a percent",
            Ty::Quantity => "a quantity with a unit",
        }
    }

    /// How to write the test the author probably meant.
    fn condition_help(self) -> &'static str {
        match self {
            Ty::Num => "compare it: `if n != 0:` (or `> 0`)",
            Ty::Str => "compare it: `if s != \"\":`",
            Ty::List => "test the length: `if xs.length > 0:`",
            Ty::Nil => "compare it: `if x != nil:`",
            _ => "compare it with `==` / `!=` to get a bool",
        }
    }
}

/// One value written to a name.
enum Write<'a> {
    Set(&'a Expr),
    Compound(AssignOp, &'a Expr),
}

/// Every value written to each name, and the names bound in ways whose
/// value isn't visible.
#[derive(Default)]
struct Writes<'a> {
    values: HashMap<String, Vec<Write<'a>>>,
    opaque: HashSet<String>,
}

impl<'a> Writes<'a> {
    fn set(&mut self, name: &str, w: Write<'a>) {
        self.values.entry(name.to_string()).or_default().push(w);
    }

    fn opaque(&mut self, name: &str) {
        self.opaque.insert(name.to_string());
    }

    fn stmts(&mut self, stmts: &'a [Stmt]) {
        for s in stmts {
            self.stmt(s);
        }
    }

    fn stmt(&mut self, s: &'a Stmt) {
        match s {
            Stmt::Let { name, value, .. } => self.set(name, Write::Set(value)),
            Stmt::Assign {
                target, op, value, ..
            } => {
                let name = match target {
                    AssignTarget::Name(n, _) => n,
                    AssignTarget::Field { name, .. } => name,
                };
                let w = if matches!(op, AssignOp::Set) {
                    Write::Set(value)
                } else {
                    Write::Compound(*op, value)
                };
                self.set(name, w);
            }
            Stmt::FunctionDecl {
                name, params, body, ..
            } => {
                self.opaque(name);
                for p in params {
                    self.opaque(&p.name);
                }
                self.stmts(body);
            }
            Stmt::For { var, body, .. } => {
                self.opaque(var);
                self.stmts(body);
            }
            Stmt::OnUpdate { param, body, .. } | Stmt::OnClassEvent { param, body, .. } => {
                self.opaque(param);
                self.stmts(body);
            }
            Stmt::Import { path, alias, .. } => self.opaque(alias.as_deref().unwrap_or(path)),
            Stmt::Decl {
                kind,
                name,
                members,
                ..
            } => {
                self.opaque(name);
                if matches!(kind, DeclKind::Visual | DeclKind::Particles) {
                    return;
                }
                for m in members {
                    match m {
                        DeclMember::Field { name, value, .. } => self.set(name, Write::Set(value)),
                        DeclMember::Method {
                            name, params, body, ..
                        } => {
                            self.opaque(name);
                            for p in params {
                                self.opaque(&p.name);
                            }
                            self.stmts(body);
                        }
                        DeclMember::State { members, .. } => {
                            for sm in members {
                                match sm {
                                    StateMember::Stmt(s) => self.stmt(s),
                                    StateMember::OnUpdate { param, body, .. } => {
                                        self.opaque(param);
                                        self.stmts(body);
                                    }
                                    StateMember::Every { body, .. }
                                    | StateMember::OnRender { body, .. }
                                    | StateMember::OnKeyPress { body, .. }
                                    | StateMember::OnPredicate { body, .. }
                                    | StateMember::OnEnter { body, .. }
                                    | StateMember::OnExit { body, .. } => self.stmts(body),
                                }
                            }
                        }
                        DeclMember::InitialState { .. } | DeclMember::Look { .. } => {}
                    }
                }
            }
            Stmt::DialogueDecl { name, body, .. } => {
                self.opaque(name);
                self.stmts(body);
            }
            Stmt::OnRender { body, .. } => self.stmts(body),
            _ => for_child_bodies(s, &mut |b| self.stmts(b)),
        }
    }
}

const MAX_DEPTH: usize = 32;

struct Checker<'a> {
    writes: Writes<'a>,
    memo: HashMap<String, Option<Ty>>,
    /// Names being typed: `None` while a type is sought, then the
    /// type assumed while checking it (see [`Checker::name_ty`]).
    assumed: HashMap<String, Option<Ty>>,
    params: Option<HashMap<String, Vec<String>>>,
    out: Vec<HabitIssue>,
}

impl<'a> Checker<'a> {
    /// Whether the program binds `name` itself, hiding a builtin.
    fn user_bound(&self, name: &str) -> bool {
        self.writes.values.contains_key(name) || self.writes.opaque.contains(name)
    }

    /// `name` / `ns.name` / `ns.sub.name` when the callee is a builtin
    /// the program doesn't rebind.
    fn builtin_name(&self, callee: &Expr) -> Option<String> {
        match callee {
            Expr::Ident { name, .. } if !self.user_bound(name) => Some(name.clone()),
            Expr::Field { object, name, .. } => match object.as_ref() {
                Expr::Ident { name: ns, .. } if !self.user_bound(ns) => {
                    Some(format!("{ns}.{name}"))
                }
                Expr::Field { .. } => Some(format!("{}.{name}", self.builtin_name(object)?)),
                _ => None,
            },
            _ => None,
        }
    }

    fn ty_of(&mut self, e: &Expr, depth: usize) -> Option<Ty> {
        if depth > MAX_DEPTH {
            return None;
        }
        match e {
            Expr::Bool { .. } => Some(Ty::Bool),
            Expr::Int { .. } | Expr::Float { .. } => Some(Ty::Num),
            Expr::Str { .. } | Expr::Interp { .. } => Some(Ty::Str),
            Expr::List { .. } | Expr::ListComp { .. } => Some(Ty::List),
            Expr::Tuple { .. } => Some(Ty::Tuple),
            Expr::Range { .. } => Some(Ty::Range),
            Expr::Spawn { .. } => Some(Ty::Entity),
            Expr::Percent { .. } => Some(Ty::Percent),
            Expr::Quantity { .. } => Some(Ty::Quantity),
            Expr::Ident { name, .. } if name == "nil" && !self.user_bound(name) => Some(Ty::Nil),
            Expr::Ident { name, .. } => self.name_ty(name, depth),
            Expr::Unary { op: UnOp::Not, .. } => Some(Ty::Bool),
            Expr::Unary {
                op: UnOp::Neg,
                operand,
                ..
            } => (self.ty_of(operand, depth + 1)? == Ty::Num).then_some(Ty::Num),
            Expr::Binary {
                op, left, right, ..
            } => match op {
                BinOp::Eq
                | BinOp::Neq
                | BinOp::Lt
                | BinOp::Gt
                | BinOp::Lte
                | BinOp::Gte
                | BinOp::In
                | BinOp::NotIn => Some(Ty::Bool),
                BinOp::And | BinOp::Or => {
                    let l = self.ty_of(left, depth + 1)?;
                    (self.ty_of(right, depth + 1)? == l).then_some(l)
                }
                _ => {
                    let l = self.ty_of(left, depth + 1)?;
                    let r = self.ty_of(right, depth + 1)?;
                    arith(*op, l, r)
                }
            },
            Expr::Call { callee, .. } => {
                (self.builtin_name(callee)?.as_str() == "vec3").then_some(Ty::Tuple)
            }
            Expr::IfExpr {
                then_expr,
                elifs,
                else_expr,
                ..
            } => {
                let t = self.ty_of(then_expr, depth + 1)?;
                for (_, x) in elifs {
                    if self.ty_of(x, depth + 1)? != t {
                        return None;
                    }
                }
                (self.ty_of(else_expr, depth + 1)? == t).then_some(t)
            }
            _ => None,
        }
    }

    /// The one type every value written to `name` has, if certain.
    fn name_ty(&mut self, name: &str, depth: usize) -> Option<Ty> {
        if let Some(t) = self.memo.get(name) {
            return *t;
        }
        if let Some(t) = self.assumed.get(name) {
            return *t;
        }
        if self.writes.opaque.contains(name) {
            return None;
        }
        let writes: Vec<(Option<BinOp>, &'a Expr)> = self
            .writes
            .values
            .get(name)
            .map(|ws| {
                ws.iter()
                    .map(|w| match w {
                        Write::Set(e) => (None, *e),
                        Write::Compound(op, e) => (
                            Some(match op {
                                AssignOp::AddAssign => BinOp::Add,
                                AssignOp::SubAssign => BinOp::Sub,
                                AssignOp::MulAssign => BinOp::Mul,
                                AssignOp::DivAssign => BinOp::Div,
                                AssignOp::Set => unreachable!("a set is Write::Set"),
                            }),
                            *e,
                        ),
                    })
                    .collect()
            })
            .unwrap_or_default();
        // Pass 1: the plain writes that don't read `name` (`var kills =
        // 0`, not `kills = kills + 1`) propose its type. While pending,
        // `name` reads as unknown, so a write that needs it is skipped.
        self.assumed.insert(name.to_string(), None);
        let mut seed: Option<Ty> = None;
        let mut agree = true;
        for (op, e) in &writes {
            if op.is_none() {
                if let Some(t) = self.ty_of(e, depth + 1) {
                    agree &= seed.is_none_or(|s| s == t);
                    seed = Some(t);
                }
            }
        }
        // Pass 2: assuming `name` has that type, every write must keep
        // it. Then by induction over the writes as they run, it always
        // does (sound, and it settles self-reference).
        let result = seed.filter(|_| agree).and_then(|t| {
            self.assumed.insert(name.to_string(), Some(t));
            for (op, e) in &writes {
                let r = self.ty_of(e, depth + 1)?;
                let got = match op {
                    None => r,
                    Some(bin) => arith(*bin, t, r)?,
                };
                if got != t {
                    return None;
                }
            }
            Some(t)
        });
        self.assumed.remove(name);
        // Results reached under another name's assumption depend on it;
        // only the outermost lookup is final.
        if self.assumed.is_empty() {
            self.memo.insert(name.to_string(), result);
        }
        result
    }

    fn params_of(&mut self, builtin: &str) -> Option<Vec<String>> {
        let table = self.params.get_or_insert_with(|| {
            crate::stdlib::manifest()
                .into_iter()
                .map(|s| (s.name, s.params))
                .collect()
        });
        table.get(builtin).cloned()
    }

    fn push(
        &mut self,
        kind: &'static str,
        is_warning: bool,
        at: &Expr,
        message: String,
        help: String,
    ) {
        self.out.push(HabitIssue {
            kind,
            is_warning,
            line: at.line(),
            col: at.col(),
            message,
            help,
        });
    }

    /// A condition that is certainly not a bool.
    fn condition(&mut self, cond: &Expr) {
        if let Some(t) = self.ty_of(cond, 0).filter(|t| *t != Ty::Bool) {
            self.push(
                "condition-always-true",
                true,
                cond,
                format!(
                    "this condition is {}, so it is always true: in Twe only `false` is false",
                    t.describe()
                ),
                t.condition_help().to_string(),
            );
        }
    }

    /// The statement-level conditions: `if` / `elif` / `while` and
    /// predicate events. (`if` expressions and comprehension filters
    /// are expressions; [`Checker::visit`] sees those.)
    fn conditions(&mut self, stmts: &[Stmt]) {
        for s in stmts {
            match s {
                Stmt::If { cond, elifs, .. } => {
                    self.condition(cond);
                    for (c, _) in elifs {
                        self.condition(c);
                    }
                }
                Stmt::While { cond, .. } => self.condition(cond),
                _ => {}
            }
            match s {
                Stmt::FunctionDecl { body, .. }
                | Stmt::OnUpdate { body, .. }
                | Stmt::OnRender { body, .. }
                | Stmt::OnClassEvent { body, .. }
                | Stmt::DialogueDecl { body, .. } => self.conditions(body),
                Stmt::Decl { kind, members, .. } => {
                    if matches!(kind, DeclKind::Visual | DeclKind::Particles) {
                        continue;
                    }
                    for m in members {
                        match m {
                            DeclMember::Method { body, .. } => self.conditions(body),
                            DeclMember::State { members, .. } => {
                                for sm in members {
                                    match sm {
                                        StateMember::Stmt(s) => {
                                            self.conditions(std::slice::from_ref(s))
                                        }
                                        StateMember::OnPredicate {
                                            predicate, body, ..
                                        } => {
                                            self.condition(predicate);
                                            self.conditions(body);
                                        }
                                        StateMember::Every { body, .. }
                                        | StateMember::OnRender { body, .. }
                                        | StateMember::OnKeyPress { body, .. }
                                        | StateMember::OnUpdate { body, .. }
                                        | StateMember::OnEnter { body, .. }
                                        | StateMember::OnExit { body, .. } => self.conditions(body),
                                    }
                                }
                            }
                            _ => {}
                        }
                    }
                }
                _ => {
                    let mut bodies: Vec<&[Stmt]> = Vec::new();
                    for_child_bodies(s, &mut |b| bodies.push(b));
                    for b in bodies {
                        self.conditions(b);
                    }
                }
            }
        }
    }

    /// Report what `e` itself (not its children) provably gets wrong.
    fn visit(&mut self, e: &Expr) {
        match e {
            Expr::IfExpr { cond, elifs, .. } => {
                self.condition(cond);
                for (c, _) in elifs {
                    self.condition(c);
                }
            }
            Expr::ListComp {
                condition: Some(c), ..
            } => self.condition(c),
            Expr::Unary {
                op: UnOp::Not,
                operand,
                ..
            } => {
                if let Some(t) = self.ty_of(operand, 0).filter(|t| *t != Ty::Bool) {
                    self.push(
                        "condition-always-false",
                        true,
                        e,
                        format!(
                            "`not` of {} is always `false`: in Twe only `false` is false",
                            t.describe()
                        ),
                        match t {
                            Ty::List => "test the length: `xs.length == 0`".to_string(),
                            Ty::Nil => "compare it: `x == nil`".to_string(),
                            Ty::Num => "compare it: `n == 0`".to_string(),
                            Ty::Str => "compare it: `s == \"\"`".to_string(),
                            _ => "compare it with `==` to get a bool".to_string(),
                        },
                    );
                }
            }
            Expr::Binary {
                op: op @ (BinOp::Add | BinOp::Sub | BinOp::Mul | BinOp::Div),
                left,
                right,
                ..
            } => {
                let (Some(l), Some(r)) = (self.ty_of(left, 0), self.ty_of(right, 0)) else {
                    return;
                };
                let strings = l == Ty::Str || r == Ty::Str;
                if strings && !(matches!(op, BinOp::Add) && l == r) {
                    let sym = match op {
                        BinOp::Add => "+",
                        BinOp::Sub => "-",
                        BinOp::Mul => "*",
                        _ => "/",
                    };
                    self.push(
                        "type-error.string-join",
                        false,
                        e,
                        format!(
                            "`{sym}` between {} and {} fails when it runs",
                            l.describe(),
                            r.describe()
                        ),
                        crate::resolve::STRING_JOIN_HELP.to_string(),
                    );
                }
            }
            Expr::Call {
                callee,
                args,
                kwargs,
                ..
            } => self.call(e, callee, args, kwargs),
            _ => {}
        }
    }

    /// A builtin call whose arguments can't bind, by the runtime's rules.
    fn call(&mut self, at: &Expr, callee: &Expr, args: &[Expr], kwargs: &[(String, Expr)]) {
        let Some(name) = self.builtin_name(callee) else {
            return;
        };
        let Some(params) = self.params_of(&name) else {
            return;
        };
        if params.is_empty() || (kwargs.is_empty() && args.len() == params.len()) {
            return;
        }
        let signature = format!("`{name}({})`", params.join(", "));
        let mut fail = |message: String| {
            let help = match name.as_str() {
                "random.int" => {
                    "it takes one range: `random.int(0..<10)` (end excluded)".to_string()
                }
                _ => format!(
                    "it is {signature}; pass each parameter once, by position or as `name: value`"
                ),
            };
            self.push("call-error.arguments", false, at, message, help);
        };
        if args.len() > params.len() {
            fail(format!(
                "{name} takes {} argument{}, got {}",
                params.len(),
                if params.len() == 1 { "" } else { "s" },
                args.len()
            ));
            return;
        }
        let mut bound = vec![false; params.len()];
        for b in bound.iter_mut().take(args.len()) {
            *b = true;
        }
        for (k, _) in kwargs {
            match params.iter().position(|p| p == k) {
                None => {
                    fail(format!("{name} has no parameter `{k}`"));
                    return;
                }
                Some(i) if bound[i] => {
                    fail(format!("{name}: `{k}` is given twice"));
                    return;
                }
                Some(i) => bound[i] = true,
            }
        }
        if let Some(i) = bound.iter().position(|b| !b) {
            fail(format!("{name} is missing its `{}` argument", params[i]));
        }
    }
}

/// `wait` / `then` in a handler that runs to completion each time it
/// fires: `on update`, `on render`, `on <Class>.death`, and a state's
/// `every`, `on key_press`, predicate and `on exit` handlers. They only
/// pause a state's entry body (and functions it calls), and fail when
/// they run anywhere else.
fn misplaced_waits(stmts: &[Stmt], out: &mut Vec<HabitIssue>) {
    for s in stmts {
        match s {
            Stmt::OnUpdate { body, .. }
            | Stmt::OnRender { body, .. }
            | Stmt::OnClassEvent { body, .. } => waits_in(body, out),
            Stmt::Decl { kind, members, .. } => {
                if matches!(kind, DeclKind::Visual | DeclKind::Particles) {
                    continue;
                }
                for m in members {
                    if let DeclMember::State { members, .. } = m {
                        for sm in members {
                            match sm {
                                StateMember::OnUpdate { body, .. }
                                | StateMember::OnRender { body, .. }
                                | StateMember::Every { body, .. }
                                | StateMember::OnKeyPress { body, .. }
                                | StateMember::OnPredicate { body, .. }
                                | StateMember::OnExit { body, .. } => waits_in(body, out),
                                StateMember::Stmt(_) | StateMember::OnEnter { .. } => {}
                            }
                        }
                    }
                }
            }
            _ => {}
        }
    }
}

fn waits_in(stmts: &[Stmt], out: &mut Vec<HabitIssue>) {
    for s in stmts {
        let word = match s {
            Stmt::Wait { line, col, .. } => Some(("wait", *line, *col)),
            Stmt::Then { line, col, .. } => Some(("then", *line, *col)),
            _ => None,
        };
        if let Some((word, line, col)) = word {
            out.push(HabitIssue {
                kind: "scope-error.wait",
                is_warning: false,
                line,
                col,
                message: format!("`{word}` can't pause this handler: it only pauses a state's entry body"),
                help: "put it directly in a `state <name>:` body (or its `on enter:`); here, count a timer down instead, or use `every <interval>:` inside a state".to_string(),
            });
        }
        match s {
            Stmt::For { body, .. } | Stmt::Then { body, .. } => waits_in(body, out),
            _ => for_child_bodies(s, &mut |b| waits_in(b, out)),
        }
    }
}

/// The type of `l op r` for the arithmetic operators, when certain.
fn arith(op: BinOp, l: Ty, r: Ty) -> Option<Ty> {
    use Ty::*;
    match (op, l, r) {
        (_, Num, Num) => Some(Num),
        (BinOp::Add, Str, Str) => Some(Str),
        (BinOp::Add | BinOp::Sub, Tuple, Tuple) => Some(Tuple),
        (BinOp::Mul, Tuple, Num) | (BinOp::Mul, Num, Tuple) | (BinOp::Div, Tuple, Num) => {
            Some(Tuple)
        }
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn issues(src: &str) -> Vec<(u32, &'static str)> {
        let toks = crate::lexer::lex(src).expect("lexes");
        let program = crate::parser::parse(&toks).expect("parses");
        check_program(&program)
            .into_iter()
            .map(|i| (i.line, i.kind))
            .collect()
    }

    #[test]
    fn builtin_arguments_follow_the_runtime_rules() {
        assert_eq!(
            issues("print(random.int(0, 10))\n"),
            vec![(1, "call-error.arguments")]
        );
        assert_eq!(issues("print(random.int(0..<10))\n"), vec![]);
        assert_eq!(
            issues("print(math.min(1))\n"),
            vec![(1, "call-error.arguments")]
        );
        assert_eq!(
            issues("print(math.min(a: 1, c: 2))\n"),
            vec![(1, "call-error.arguments")]
        );
        assert_eq!(
            issues("print(math.min(1, a: 2))\n"),
            vec![(1, "call-error.arguments")]
        );
        assert_eq!(issues("print(math.min(b: 1, a: 2))\n"), vec![]);
        // A program that defines the name means its own function.
        assert_eq!(
            issues("function rect(a):\n    return a\nprint(rect(1))\n"),
            vec![]
        );
        // Manifest entries with no parameters check their own arguments.
        assert_eq!(issues("print(random.float(0, 1))\n"), vec![]);
    }

    #[test]
    fn conditions_that_cannot_be_false() {
        assert_eq!(
            issues("let n = 0\nif n:\n    print(1)\n"),
            vec![(2, "condition-always-true")]
        );
        assert_eq!(
            issues("var xs = []\nwhile xs:\n    xs.pop_back()\n"),
            vec![(2, "condition-always-true")]
        );
        assert_eq!(
            issues("var t = nil\nif not t:\n    print(1)\n"),
            vec![(2, "condition-always-false")]
        );
        // `+=` keeps a number a number.
        assert_eq!(
            issues("var c = 0\nc += 1\nif c:\n    print(c)\n"),
            vec![(3, "condition-always-true")]
        );
        // Bools, comparisons and unknowns are fine.
        assert_eq!(
            issues("var alive = false\nif alive:\n    print(1)\n"),
            vec![]
        );
        assert_eq!(issues("let n = 0\nif n != 0:\n    print(1)\n"), vec![]);
        // `t` is later an entity: still never false, but the write's
        // value (a call result) is unknown, so say nothing.
        assert_eq!(
            issues("var t = nil\nt = random.choice([1])\nif t:\n    print(1)\n"),
            vec![]
        );
        // A parameter could be anything.
        assert_eq!(
            issues("function f(x):\n    if x:\n        return 1\n    return 0\nlet x = 0\n"),
            vec![]
        );
    }

    #[test]
    fn wait_only_in_entry_bodies() {
        let state = |body: &str| format!("scene G:\n    initial: a\n    state a:\n{body}");
        assert_eq!(issues(&state("        wait 1s\n")), vec![]);
        assert_eq!(
            issues(&state("        on enter:\n            wait 1s\n")),
            vec![]
        );
        assert_eq!(
            issues(&state(
                "        on update(dt):\n            if true:\n                wait 1s\n"
            )),
            vec![(6, "scope-error.wait")]
        );
        assert_eq!(
            issues(&state("        every 1s:\n            wait 1s\n")),
            vec![(5, "scope-error.wait")]
        );
        assert_eq!(
            issues("on update(dt):\n    wait 1s\n"),
            vec![(2, "scope-error.wait")]
        );
        // A function may wait (when a state's entry body calls it).
        assert_eq!(issues("function f():\n    wait 1s\n"), vec![]);
    }

    #[test]
    fn strings_only_add_to_strings() {
        assert_eq!(
            issues("let hp = 5\nprint(\"hp: \" + hp)\n"),
            vec![(2, "type-error.string-join")]
        );
        assert_eq!(issues("print(\"a\" + \"b\")\n"), vec![]);
        assert_eq!(
            issues("print(\"ab\" * 3)\n"),
            vec![(1, "type-error.string-join")]
        );
        assert_eq!(issues("let hp = 5\nprint(\"hp: {hp}\")\n"), vec![]);
    }

    #[test]
    fn fields_count_every_write() {
        let src = "entity E:\n    var hp = 10\n    function hit():\n        if hp:\n            hp -= 1\n";
        assert_eq!(issues(src), vec![(4, "condition-always-true")]);
        // Written a bool somewhere: unknown.
        let src = "entity E:\n    var dead = 0\n    function hit():\n        if dead:\n            dead = true\n";
        assert_eq!(issues(src), vec![]);
    }
}
