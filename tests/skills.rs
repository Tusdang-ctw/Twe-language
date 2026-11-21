//! The agent skills in `skills/` are real (2026-11-21).
//!
//! Each `skills/<name>/SKILL.md` is an Agent Skill (agentskills.io): a
//! file a coding agent loads when a task matches its description. They
//! teach agents to write Twe, so a skill that drifts from the language
//! teaches broken programs — the primer's lesson (`tests/primer.rs`).
//! This checks:
//! - the format: frontmatter with exactly `name` (= the folder) and
//!   `description` (≤ 1024 chars, with a "Not for" clause), under 500
//!   lines, a `## Gotchas` and a dated `## Version notes` section, and
//!   relative links that resolve;
//! - every ```` ```twe ```` block verifies with no errors or warnings;
//! - every `namespace.function(` named anywhere in a skill, where the
//!   namespace is a stdlib one, is a real builtin;
//! - `twe-core`'s copy of the primer is the primer.

use std::collections::BTreeSet;
use std::fs;
use std::path::{Path, PathBuf};

use twec::verify::{verify_program, Severity};

fn skills_dir() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("skills")
}

fn skills() -> Vec<(String, String)> {
    let mut out = Vec::new();
    for entry in fs::read_dir(skills_dir()).expect("skills/ exists") {
        let dir = entry.unwrap().path();
        let file = dir.join("SKILL.md");
        if file.is_file() {
            let name = dir.file_name().unwrap().to_string_lossy().into_owned();
            let text = fs::read_to_string(&file).unwrap().replace("\r\n", "\n");
            out.push((name, text));
        }
    }
    out.sort();
    assert!(
        out.len() >= 3,
        "expected the twe-core, twe-3d and twe-ship skills"
    );
    out
}

/// `(frontmatter keys → values, body)`. Values of `key: >` folded
/// blocks are joined with spaces.
fn frontmatter(text: &str) -> (Vec<(String, String)>, &str) {
    let rest = text
        .strip_prefix("---\n")
        .expect("SKILL.md starts with ---");
    let end = rest.find("\n---\n").expect("frontmatter ends with ---");
    let (head, body) = (&rest[..end], &rest[end + 5..]);
    let mut keys: Vec<(String, String)> = Vec::new();
    for line in head.lines() {
        if let Some(cont) = line.strip_prefix("  ") {
            let last = keys.last_mut().expect("a continuation follows a key");
            if !last.1.is_empty() {
                last.1.push(' ');
            }
            last.1.push_str(cont.trim());
        } else {
            let (k, v) = line.split_once(':').expect("key: value");
            let v = v.trim();
            keys.push((
                k.to_string(),
                if v == ">" {
                    String::new()
                } else {
                    v.to_string()
                },
            ));
        }
    }
    (keys, body)
}

#[test]
fn skills_follow_the_agent_skill_format() {
    for (dir, text) in skills() {
        let (keys, body) = frontmatter(&text);
        let names: Vec<&str> = keys.iter().map(|(k, _)| k.as_str()).collect();
        assert_eq!(names, ["name", "description"], "{dir}: frontmatter keys");
        let name = &keys[0].1;
        assert_eq!(name, &dir, "{dir}: name must equal the folder");
        assert!(
            name.len() <= 64
                && name.split('-').all(|p| !p.is_empty()
                    && p.bytes()
                        .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit())),
            "{dir}: name must be lowercase letters, digits and single hyphens"
        );
        let description = &keys[1].1;
        assert!(
            !description.is_empty() && description.len() <= 1024,
            "{dir}: description is {} chars",
            description.len()
        );
        assert!(
            !description.contains('<'),
            "{dir}: no angle brackets in the description"
        );
        assert!(
            description.contains("Not for"),
            "{dir}: say which skill owns the nearby work"
        );
        assert!(
            text.lines().count() < 500,
            "{dir}: keep SKILL.md under 500 lines"
        );
        assert!(
            body.contains("\n## Gotchas\n"),
            "{dir}: needs a ## Gotchas section"
        );
        assert!(
            body.contains("\n## Version notes\n") && body.contains("Last verified 20"),
            "{dir}: needs a dated ## Version notes section"
        );
        // Relative links resolve.
        for (i, _) in body.match_indices("](") {
            let target = &body[i + 2..];
            let target = &target[..target.find(')').unwrap()];
            if target.starts_with("http") || target.starts_with('#') {
                continue;
            }
            let path = skills_dir().join(&dir).join(target);
            assert!(path.is_file(), "{dir}: link to {target} doesn't resolve");
        }
    }
}

/// The bodies of every ```` ```twe ```` block in `text`, with the line
/// each starts on.
fn twe_blocks(text: &str) -> Vec<(usize, String)> {
    let mut out = Vec::new();
    let mut lines = text.lines().enumerate();
    while let Some((n, line)) = lines.next() {
        if line.trim() == "```twe" {
            let body: Vec<&str> = lines
                .by_ref()
                .map(|(_, l)| l)
                .take_while(|l| l.trim() != "```")
                .collect();
            out.push((n + 2, body.join("\n") + "\n"));
        }
    }
    out
}

#[test]
fn every_twe_block_in_a_skill_verifies_clean() {
    let mut count = 0;
    for (dir, text) in skills() {
        for (line, source) in twe_blocks(&text) {
            count += 1;
            let report = verify_program(&source);
            let noisy = report
                .diagnostics
                .iter()
                .any(|d| matches!(d.severity, Severity::Error | Severity::Warning));
            assert!(
                !noisy,
                "skills/{dir}/SKILL.md:{line} doesn't verify clean:\n{source}\n{}",
                report.to_json()
            );
        }
    }
    assert!(count >= 3, "found {count} twe blocks");
}

#[test]
fn every_builtin_a_skill_names_exists() {
    let manifest: BTreeSet<String> = twec::stdlib::manifest()
        .into_iter()
        .map(|s| s.name)
        .collect();
    let namespaces: BTreeSet<&str> = manifest
        .iter()
        .filter_map(|n| n.split_once('.').map(|(ns, _)| ns))
        .collect();
    let is_ident = |b: u8| b.is_ascii_alphanumeric() || b == b'_';
    for (dir, text) in skills() {
        let bytes = text.as_bytes();
        for (i, _) in text.match_indices('(') {
            // Walk back over `ns.name` immediately before the `(`.
            let mut start = i;
            while start > 0 && (is_ident(bytes[start - 1]) || bytes[start - 1] == b'.') {
                start -= 1;
            }
            let called = &text[start..i];
            let Some((ns, _)) = called.split_once('.') else {
                continue;
            };
            if namespaces.contains(ns) {
                assert!(
                    manifest.contains(called),
                    "skills/{dir}/SKILL.md names `{called}(`, which isn't a builtin (twec stdlib)"
                );
            }
        }
    }
}

#[test]
fn the_core_skill_carries_the_current_primer() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    let canonical = fs::read_to_string(root.join("docs/llm-primer.md"))
        .unwrap()
        .replace("\r\n", "\n");
    let copy = fs::read_to_string(skills_dir().join("twe-core/references/primer.md"))
        .unwrap()
        .replace("\r\n", "\n");
    assert!(
        copy == canonical,
        "skills/twe-core/references/primer.md differs from docs/llm-primer.md; \
         copy it again: cp docs/llm-primer.md skills/twe-core/references/primer.md"
    );
}
