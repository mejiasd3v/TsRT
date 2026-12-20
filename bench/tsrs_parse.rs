//! Standalone TSRS parser benchmark/differential driver.
//!
//! Usage:
//!   tsrs-parse --parse FILE.ts 0         dump one line per AST node (preorder):
//!                                        `kind pos end depth`
//!   tsrs-parse --parse FILE.ts REPEATS   independently parse FILE.ts to an AST and
//!                                        traverse it REPEATS times in-process, then
//!                                        print `<total_nodes> <checksum>`
//!
//! Invokes upstream `tsrs_parser::parse_source_file_embedded` with `ScriptKind::TS`.
//! Traversal visits `SourceFile` at depth 0 and all ordinary children (including
//! operator/punctuation tokens and `EndOfFile`, with no synthetic `NodeArray` nodes)
//! via native `Node::for_each_child_static`.
//!
//! Span convention: `pos` is TSRS's full-start UTF-8 byte offset (including leading
//! trivia); `end` is the exclusive UTF-8 byte end offset; `kind` is the 0-based raw
//! `tsrs_ast::Kind` discriminant (`i16`).
//!
//! Arena safety: each parse runs inside a fresh unregistered `Region::new_scratch`
//! entered with `Region::enter()` (NOT `enter_scratch()`, so `escape_scratch()` in
//! `parse_source_file_worker` is a no-op and the `SourceFile` stays inside the
//! region). Each region is dropped at the end of its iteration rather than rewound,
//! because `arena_rewind` truncates `DropList` without running destructors and does
//! not run `on_free` hooks (such as `unregister_source_text`).

use std::io::{BufWriter, Write};
use std::process::ExitCode;

use tsrs_ast::{Kind, Node, SourceFile, SourceFileParseOptions};
use tsrs_core::arena::Region;
use tsrs_core::tspath::Path;
use tsrs_core::{P, ScriptKind, SourcePos, TextPos};

#[global_allocator]
static ALLOCATOR: mimalloc_safe::MiMalloc = mimalloc_safe::MiMalloc;

const SCRATCH_INITIAL_BYTES: usize = 64 * 1024;
const USAGE: &str = "usage: tsrs-parse --parse FILE.ts REPEATS";

#[inline]
fn pos_value(pos: TextPos) -> u32 {
    pos.expect_source("unexpected synthetic node position in parsed AST")
}

#[inline]
fn update_checksum(mut checksum: u64, kind: Kind, pos: u32, end: u32, depth: u64) -> u64 {
    checksum = checksum.wrapping_mul(31).wrapping_add(u64::from(kind as i16 as u16));
    checksum = checksum.wrapping_mul(31).wrapping_add(u64::from(pos));
    checksum = checksum.wrapping_mul(31).wrapping_add(u64::from(end));
    checksum = checksum.wrapping_mul(31).wrapping_add(depth);
    checksum
}

fn format_diagnostics(file: P<SourceFile>) -> Option<String> {
    let diags = file.diagnostics();
    if diags.is_empty() {
        return None;
    }
    let mut msg = String::new();
    for diag in diags {
        let pos = diag.pos().map_or(-1_i64, i64::from);
        let end = diag.end().map_or(-1_i64, i64::from);
        let localized = diag.localize();
        use std::fmt::Write as _;
        let _ = writeln!(msg, "tsrs-parse: syntax error TS{} [{pos}..{end}]: {localized}", diag.code());
    }
    Some(msg)
}

fn dump_node(
    out: &mut BufWriter<std::io::StdoutLock<'_>>,
    node: P<Node>,
    depth: u64,
) -> std::io::Result<()> {
    writeln!(
        out,
        "{} {} {} {}",
        node.kind() as i16,
        pos_value(node.pos()),
        pos_value(node.end()),
        depth
    )?;
    let mut io_err: Option<std::io::Error> = None;
    node.for_each_child_static(&mut |child| {
        if let Err(err) = dump_node(out, child, depth + 1) {
            io_err = Some(err);
            return true;
        }
        false
    });
    if let Some(err) = io_err {
        return Err(err);
    }
    Ok(())
}

fn walk_node(node: P<Node>, depth: u64, total_nodes: &mut u64, checksum: &mut u64) {
    *total_nodes = total_nodes.wrapping_add(1);
    *checksum = update_checksum(
        *checksum,
        node.kind(),
        pos_value(node.pos()),
        pos_value(node.end()),
        depth,
    );
    node.for_each_child_static(&mut |child| {
        walk_node(child, depth + 1, total_nodes, checksum);
        false
    });
}

fn make_parse_options(path: &std::path::Path) -> Result<SourceFileParseOptions, String> {
    let abs = std::path::absolute(path)
        .map_err(|err| format!("failed to resolve {}: {err}", path.display()))?;
    let file_name = tsrs_core::tspath::normalize_path(&abs.to_string_lossy());
    Ok(SourceFileParseOptions {
        path: Path::new(file_name.clone()),
        file_name,
        ..SourceFileParseOptions::default()
    })
}

fn dump_ast(opts: SourceFileParseOptions, text: &'static str) -> Result<(), String> {
    let region = Region::new_scratch(SCRATCH_INITIAL_BYTES);
    let scope = region.enter();
    let file = tsrs_parser::parse_source_file_embedded(opts, text, ScriptKind::TS);
    let diag_err = format_diagnostics(file);
    if let Some(msg) = diag_err {
        drop(scope);
        drop(region);
        eprint!("{msg}");
        return Err("parse failed due to syntax error(s)".to_string());
    }

    let stdout = std::io::stdout();
    let mut out = BufWriter::new(stdout.lock());
    let io_res = dump_node(&mut out, file.as_node(), 0).and_then(|()| out.flush());
    drop(scope);
    drop(region);
    io_res.map_err(|err| format!("stdout write failed: {err}"))
}

fn parse_repeats(
    base_opts: SourceFileParseOptions,
    text: &'static str,
    repeats: u64,
) -> Result<(u64, u64), String> {
    let mut total_nodes: u64 = 0;
    let mut checksum: u64 = 0;

    for _ in 0..repeats {
        let region = Region::new_scratch(SCRATCH_INITIAL_BYTES);
        let scope = region.enter();
        let file =
            tsrs_parser::parse_source_file_embedded(base_opts.clone(), text, ScriptKind::TS);
        if let Some(msg) = format_diagnostics(file) {
            drop(scope);
            drop(region);
            eprint!("{msg}");
            return Err("parse failed due to syntax error(s)".to_string());
        }
        walk_node(file.as_node(), 0, &mut total_nodes, &mut checksum);
        drop(scope);
        drop(region);
    }

    Ok((total_nodes, checksum))
}

fn run() -> Result<(), String> {
    let mut args = std::env::args_os().skip(1);
    let mode = args.next().ok_or_else(|| USAGE.to_string())?;
    if mode != "--parse" {
        return Err(USAGE.to_string());
    }
    let path = args.next().ok_or_else(|| USAGE.to_string())?;
    let repeats_arg = args.next().ok_or_else(|| USAGE.to_string())?;
    if args.next().is_some() {
        return Err(USAGE.to_string());
    }

    let repeats_str = repeats_arg
        .to_str()
        .ok_or_else(|| "REPEATS must be a non-negative integer".to_string())?;
    let repeats: u64 = repeats_str
        .parse()
        .map_err(|_| format!("invalid REPEATS value: {repeats_str}"))?;

    let bytes = std::fs::read(&path)
        .map_err(|err| format!("failed to read {}: {err}", path.to_string_lossy()))?;
    if bytes.len() > SourcePos::MAX as usize {
        return Err(format!("file exceeds SourcePos::MAX bytes: {}", bytes.len()));
    }
    let text = String::from_utf8(bytes)
        .map_err(|_| format!("file is not valid UTF-8: {}", path.to_string_lossy()))?;
    let opts = make_parse_options(std::path::Path::new(&path))?;
    // Leaked once per process invocation; bounded by the single input file size.
    let text: &'static str = Box::leak(text.into_boxed_str());

    if repeats == 0 {
        dump_ast(opts, text)?;
    } else {
        let (total_nodes, checksum) = parse_repeats(opts, text, repeats)?;
        println!("{total_nodes} {checksum}");
    }
    Ok(())
}

fn main() -> ExitCode {
    #[cfg(all(target_os = "linux", not(miri)))]
    tsrs_core::allocator::init_mimalloc();

    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(msg) => {
            eprintln!("tsrs-parse: {msg}");
            ExitCode::FAILURE
        }
    }
}
