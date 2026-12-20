//! Standalone TSRS binder benchmark/differential driver.
//!
//! Usage:
//!   tsrs-bind FILE.ts 0               dump one line per named declaration in AST preorder:
//!                                     `declaration_kind name_pos name_end scope_kind scope_pos scope_end symbol_flags first_name_pos declaration_count`
//!   tsrs-bind FILE.ts REPEATS         read FILE.ts once, parse and bind to a fresh AST + symbol tables
//!                                     REPEATS times in-process, collect the same 9-field rows, and print:
//!                                     `<total_rows> <checksum>` (no clock calls)
//!   tsrs-bind --bind-time FILE.ts REPEATS
//!                                     same as REPEATS >= 1, timing only `tsrs_binder::bind_source_file`
//!                                     per iteration with `std::time::Instant` (no batching), printing
//!                                     `<total_rows> <checksum>` on stdout and `bind_ns <total>` on stderr
//!                                     on success only.
//!
//! Invokes upstream `tsrs_parser::parse_source_file_embedded` (`ScriptKind::TS`) followed by
//! `tsrs_binder::bind_source_file`, with no type checker.
//!
//! Covered declarations: named `FunctionDeclaration`, `Parameter`, and `VariableDeclaration`
//! nodes in AST preorder (`Node::for_each_child_static`). Method signature parameters, declarations
//! with binding-pattern names (`ObjectBindingPattern` / `ArrayBindingPattern`), and missing names are skipped.
//!
//! Arena safety: each iteration runs inside a fresh unregistered `Region::new_scratch` entered
//! with `Region::enter()` (NOT `enter_scratch()`, matching `bench/tsrs_parse.rs` so the
//! `SourceFile`, AST, symbols, flow nodes, and symbol tables stay inside the region). Dropping
//! the region at the end of each iteration frees all arena allocations, drops `SymbolTable`
//! backing maps via the region's `DropList`, and invokes `on_free` (`unregister_source_text`).
//!
//! Diagnostics:
//!   - Syntax diagnostics (`file.diagnostics()`): exit 1, non-empty stderr, empty stdout.
//!   - Bind diagnostics (`file.bind_diagnostics()`): exit 1, one `TS<code> <start> <length>` line
//!     per diagnostic on stderr (unsigned decimal UTF-8 byte offsets), empty stdout.

use std::io::{BufWriter, Write};
use std::process::ExitCode;
use std::time::Instant;

use tsrs_ast::{Kind, Node, SourceFile, SourceFileParseOptions, Symbol};
use tsrs_binder::ContainerFlags;
use tsrs_core::arena::Region;
use tsrs_core::tspath::Path;
use tsrs_core::{P, ScriptKind, SourcePos, TextPos};

#[global_allocator]
static ALLOCATOR: mimalloc_safe::MiMalloc = mimalloc_safe::MiMalloc;

const SCRATCH_INITIAL_BYTES: usize = 64 * 1024;
const USAGE: &str = "usage: tsrs-bind [--bind-time] FILE.ts REPEATS";

#[derive(Clone, Copy)]
struct DeclRow {
    decl_kind: Kind,
    name_pos: u32,
    name_end: u32,
    scope_kind: Kind,
    scope_pos: u32,
    scope_end: u32,
    symbol_flags: u32,
    first_name_pos: u32,
    declaration_count: u64,
}

#[inline]
fn pos_value(pos: TextPos) -> u32 {
    pos.expect_source("unexpected synthetic node position in AST")
}

#[inline]
fn push_field(checksum: &mut u64, value: u64) {
    *checksum = checksum.wrapping_mul(31).wrapping_add(value);
}

#[inline]
fn update_checksum(checksum: &mut u64, row: DeclRow) {
    push_field(checksum, u64::from(row.decl_kind as i16 as u16));
    push_field(checksum, u64::from(row.name_pos));
    push_field(checksum, u64::from(row.name_end));
    push_field(checksum, u64::from(row.scope_kind as i16 as u16));
    push_field(checksum, u64::from(row.scope_pos));
    push_field(checksum, u64::from(row.scope_end));
    push_field(checksum, u64::from(row.symbol_flags));
    push_field(checksum, u64::from(row.first_name_pos));
    push_field(checksum, row.declaration_count);
}

fn format_syntax_diagnostics(file: P<SourceFile>) -> Option<String> {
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
        let _ = writeln!(
            msg,
            "tsrs-bind: syntax error TS{} [{pos}..{end}]: {localized}",
            diag.code()
        );
    }
    Some(msg)
}

fn format_bind_diagnostics(file: P<SourceFile>) -> Option<String> {
    let diags = file.bind_diagnostics();
    if diags.is_empty() {
        return None;
    }
    let mut msg = String::new();
    for diag in diags {
        use std::fmt::Write as _;
        let code = diag.code();
        match (u32::try_from(code), diag.pos(), diag.len()) {
            (Ok(code), Some(start), Some(len)) => {
                let _ = writeln!(msg, "TS{code} {start} {len}");
            }
            _ => {
                let _ = writeln!(
                    msg,
                    "tsrs-bind: bind diagnostic TS{code} missing valid unsigned span (pos={:?}, len={:?}): {}",
                    diag.pos(),
                    diag.len(),
                    diag.localize()
                );
            }
        }
    }
    Some(msg)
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

fn verify_owner_symbol_table(node: P<Node>, owner: P<Node>, symbol: P<Symbol>) -> Result<(), String> {
    if let Some(local_sym) = node.exportable_data().and_then(|d| d.local_symbol.get()) {
        let locals = owner.locals().ok_or_else(|| {
            format!(
                "owner {:?} at {}..{} has no locals table for exported {:?}",
                owner.kind(),
                pos_value(owner.pos()),
                pos_value(owner.end()),
                node.kind()
            )
        })?;
        let found_local = locals.lookup(local_sym.name()).ok_or_else(|| {
            format!(
                "local symbol {:?} missing from owner {:?} locals at {}..{}",
                local_sym.name(),
                owner.kind(),
                pos_value(owner.pos()),
                pos_value(owner.end())
            )
        })?;
        if found_local != local_sym {
            return Err(format!(
                "local symbol {:?} in owner {:?} locals does not match node local_symbol",
                local_sym.name(),
                owner.kind()
            ));
        }
        let exports = owner.symbol().and_then(|s| s.exports()).ok_or_else(|| {
            format!(
                "owner {:?} has no exports table for exported {:?}",
                owner.kind(),
                symbol.name()
            )
        })?;
        let found_export = exports.lookup(symbol.name()).ok_or_else(|| {
            format!(
                "export symbol {:?} missing from owner {:?} exports",
                symbol.name(),
                owner.kind()
            )
        })?;
        if found_export != symbol {
            return Err(format!(
                "export symbol {:?} in owner {:?} exports does not match node symbol",
                symbol.name(),
                owner.kind()
            ));
        }
        return Ok(());
    }

    let locals = owner.locals().ok_or_else(|| {
        format!(
            "owner {:?} at {}..{} has no locals table for {:?} {:?}",
            owner.kind(),
            pos_value(owner.pos()),
            pos_value(owner.end()),
            node.kind(),
            symbol.name()
        )
    })?;
    let found = locals.lookup(symbol.name()).ok_or_else(|| {
        format!(
            "symbol {:?} missing from owner {:?} locals at {}..{}",
            symbol.name(),
            owner.kind(),
            pos_value(owner.pos()),
            pos_value(owner.end())
        )
    })?;
    if found != symbol {
        return Err(format!(
            "symbol {:?} in owner {:?} locals does not match bound declaration symbol (declaration kind {:?} at {}..{})",
            symbol.name(),
            owner.kind(),
            node.kind(),
            pos_value(node.pos()),
            pos_value(node.end())
        ));
    }
    Ok(())
}

fn extract_row(
    node: P<Node>,
    container: Option<P<Node>>,
    block_scope_container: Option<P<Node>>,
) -> Result<Option<DeclRow>, String> {
    let decl_kind = node.kind();
    let owner = match decl_kind {
        Kind::FunctionDeclaration => block_scope_container,
        // Signature parameters bind only within the type member.
        Kind::Parameter if container.is_some_and(|owner| owner.kind() == Kind::MethodSignature) => {
            return Ok(None);
        }
        Kind::Parameter => container,
        Kind::VariableDeclaration => {
            if tsrs_ast::is_block_or_catch_scoped(node) {
                block_scope_container
            } else {
                container
            }
        }
        _ => return Ok(None),
    };

    let Some(name_node) = node.name() else {
        return Ok(None);
    };
    if tsrs_ast::is_binding_pattern(name_node) {
        return Ok(None);
    }

    let owner = owner.ok_or_else(|| {
        format!(
            "missing defining scope owner for {:?} at {}..{}",
            decl_kind,
            pos_value(node.pos()),
            pos_value(node.end())
        )
    })?;

    let symbol = node
        .declaration_data()
        .and_then(|d| d.symbol.get())
        .ok_or_else(|| {
            format!(
                "missing bound symbol for {:?} at {}..{}",
                decl_kind,
                pos_value(node.pos()),
                pos_value(node.end())
            )
        })?;

    verify_owner_symbol_table(node, owner, symbol)?;

    let decls = symbol.declarations();
    let first_decl = decls.first().copied().ok_or_else(|| {
        format!(
            "bound symbol {:?} has empty declarations list for {:?} at {}..{}",
            symbol.name(),
            decl_kind,
            pos_value(node.pos()),
            pos_value(node.end())
        )
    })?;
    let first_name_node = first_decl.name().ok_or_else(|| {
        format!(
            "first merged declaration {:?} at {}..{} for symbol {:?} has no name node",
            first_decl.kind(),
            pos_value(first_decl.pos()),
            pos_value(first_decl.end()),
            symbol.name()
        )
    })?;

    Ok(Some(DeclRow {
        decl_kind,
        name_pos: pos_value(name_node.pos()),
        name_end: pos_value(name_node.end()),
        scope_kind: owner.kind(),
        scope_pos: pos_value(owner.pos()),
        scope_end: pos_value(owner.end()),
        symbol_flags: symbol.flags().bits(),
        first_name_pos: pos_value(first_name_node.pos()),
        declaration_count: decls.len() as u64,
    }))
}

fn walk_bound_ast(
    node: P<Node>,
    container: Option<P<Node>>,
    block_scope_container: Option<P<Node>>,
    emit: &mut impl FnMut(DeclRow) -> Result<(), String>,
) -> Result<(), String> {
    if let Some(row) = extract_row(node, container, block_scope_container)? {
        emit(row)?;
    }

    let mut next_container = container;
    let mut next_block_scope_container = block_scope_container;
    let flags = tsrs_binder::get_container_flags(node);
    if flags.intersects(ContainerFlags::IsContainer) {
        next_container = Some(node);
        next_block_scope_container = Some(node);
    } else if flags.intersects(ContainerFlags::IsBlockScopedContainer) {
        next_block_scope_container = Some(node);
    }

    let mut err: Option<String> = None;
    node.for_each_child_static(&mut |child| {
        if let Err(e) = walk_bound_ast(child, next_container, next_block_scope_container, emit) {
            err = Some(e);
            return true;
        }
        false
    });
    if let Some(e) = err {
        return Err(e);
    }
    Ok(())
}

enum RunError {
    Message(String),
    AlreadyReported,
}

impl From<String> for RunError {
    fn from(msg: String) -> Self {
        Self::Message(msg)
    }
}

fn parse_and_bind(opts: SourceFileParseOptions, text: &'static str) -> Result<P<SourceFile>, RunError> {
    let file = tsrs_parser::parse_source_file_embedded(opts, text, ScriptKind::TS);
    if let Some(msg) = format_syntax_diagnostics(file) {
        eprint!("{msg}");
        return Err(RunError::AlreadyReported);
    }
    if file.is_bound() {
        return Err(RunError::Message(
            "unexpected pre-bound AST returned by parser".to_string(),
        ));
    }
    tsrs_binder::bind_source_file(file);
    if !file.is_bound() {
        return Err(RunError::Message(
            "source file was not marked bound after bind_source_file".to_string(),
        ));
    }
    if let Some(msg) = format_bind_diagnostics(file) {
        eprint!("{msg}");
        return Err(RunError::AlreadyReported);
    }
    Ok(file)
}

fn dump_bindings(opts: SourceFileParseOptions, text: &'static str) -> Result<(), RunError> {
    let region = Region::new_scratch(SCRATCH_INITIAL_BYTES);
    let scope = region.enter();
    let file = match parse_and_bind(opts, text) {
        Ok(file) => file,
        Err(err) => {
            drop(scope);
            drop(region);
            return Err(err);
        }
    };

    let stdout = std::io::stdout();
    let mut out = BufWriter::new(stdout.lock());
    let walk_res = walk_bound_ast(file.as_node(), None, None, &mut |row| {
        writeln!(
            out,
            "{} {} {} {} {} {} {} {} {}",
            row.decl_kind as i16,
            row.name_pos,
            row.name_end,
            row.scope_kind as i16,
            row.scope_pos,
            row.scope_end,
            row.symbol_flags,
            row.first_name_pos,
            row.declaration_count,
        )
        .map_err(|err| format!("stdout write failed: {err}"))
    })
    .and_then(|()| out.flush().map_err(|err| format!("stdout write failed: {err}")));

    drop(scope);
    drop(region);
    walk_res.map_err(RunError::Message)
}

fn bind_repeats(
    base_opts: SourceFileParseOptions,
    text: &'static str,
    repeats: u64,
) -> Result<(u64, u64), RunError> {
    let mut total_rows: u64 = 0;
    let mut checksum: u64 = 0;

    for _ in 0..repeats {
        let region = Region::new_scratch(SCRATCH_INITIAL_BYTES);
        let scope = region.enter();
        let file = match parse_and_bind(base_opts.clone(), text) {
            Ok(file) => file,
            Err(err) => {
                drop(scope);
                drop(region);
                return Err(err);
            }
        };
        let walk_res = walk_bound_ast(file.as_node(), None, None, &mut |row| {
            total_rows = total_rows.wrapping_add(1);
            update_checksum(&mut checksum, row);
            Ok(())
        });
        drop(scope);
        drop(region);
        walk_res.map_err(RunError::Message)?;
    }

    Ok((total_rows, checksum))
}

fn parse_and_bind_timed(
    opts: SourceFileParseOptions,
    text: &'static str,
) -> Result<(P<SourceFile>, u64), RunError> {
    let file = tsrs_parser::parse_source_file_embedded(opts, text, ScriptKind::TS);
    if let Some(msg) = format_syntax_diagnostics(file) {
        eprint!("{msg}");
        return Err(RunError::AlreadyReported);
    }
    if file.is_bound() {
        return Err(RunError::Message(
            "unexpected pre-bound AST returned by parser".to_string(),
        ));
    }
    let t0 = Instant::now();
    tsrs_binder::bind_source_file(file);
    let elapsed = t0.elapsed();
    let bind_ns = elapsed
        .as_secs()
        .checked_mul(1_000_000_000)
        .and_then(|s| s.checked_add(u64::from(elapsed.subsec_nanos())))
        .ok_or_else(|| RunError::Message("bind elapsed nanoseconds overflowed u64".to_string()))?;
    if !file.is_bound() {
        return Err(RunError::Message(
            "source file was not marked bound after bind_source_file".to_string(),
        ));
    }
    if let Some(msg) = format_bind_diagnostics(file) {
        eprint!("{msg}");
        return Err(RunError::AlreadyReported);
    }
    Ok((file, bind_ns))
}

fn bind_repeats_timed(
    base_opts: SourceFileParseOptions,
    text: &'static str,
    repeats: u64,
) -> Result<(u64, u64, u64), RunError> {
    let mut total_rows: u64 = 0;
    let mut checksum: u64 = 0;
    let mut total_bind_ns: u64 = 0;

    for _ in 0..repeats {
        let region = Region::new_scratch(SCRATCH_INITIAL_BYTES);
        let scope = region.enter();
        let (file, bind_ns) = match parse_and_bind_timed(base_opts.clone(), text) {
            Ok(pair) => pair,
            Err(err) => {
                drop(scope);
                drop(region);
                return Err(err);
            }
        };
        total_bind_ns = match total_bind_ns.checked_add(bind_ns) {
            Some(total) => total,
            None => {
                drop(scope);
                drop(region);
                return Err(RunError::Message(
                    "accumulated bind_ns overflowed u64".to_string(),
                ));
            }
        };
        let walk_res = walk_bound_ast(file.as_node(), None, None, &mut |row| {
            total_rows = total_rows.wrapping_add(1);
            update_checksum(&mut checksum, row);
            Ok(())
        });
        drop(scope);
        drop(region);
        walk_res.map_err(RunError::Message)?;
    }

    if total_bind_ns == 0 {
        return Err(RunError::Message(
            "bind_ns measured 0; expected positive monotonic elapsed nanoseconds".to_string(),
        ));
    }
    Ok((total_rows, checksum, total_bind_ns))
}

fn run() -> Result<(), RunError> {
    let mut args = std::env::args_os().skip(1);
    let first = args.next().ok_or_else(|| USAGE.to_string())?;
    let (bind_time, path) = if first == "--bind-time" {
        let path = args.next().ok_or_else(|| USAGE.to_string())?;
        (true, path)
    } else {
        (false, first)
    };
    let repeats_arg = args.next().ok_or_else(|| USAGE.to_string())?;
    if args.next().is_some() {
        return Err(USAGE.to_string().into());
    }

    let repeats_str = repeats_arg
        .to_str()
        .ok_or_else(|| "REPEATS must be a non-negative integer".to_string())?;
    let repeats: u64 = repeats_str
        .parse()
        .map_err(|_| format!("invalid REPEATS value: {repeats_str}"))?;
    if bind_time && repeats == 0 {
        return Err("--bind-time requires REPEATS >= 1".to_string().into());
    }

    let bytes = std::fs::read(&path)
        .map_err(|err| format!("failed to read {}: {err}", path.to_string_lossy()))?;
    if bytes.len() > SourcePos::MAX as usize {
        return Err(format!("file exceeds SourcePos::MAX bytes: {}", bytes.len()).into());
    }
    let text = String::from_utf8(bytes)
        .map_err(|_| format!("file is not valid UTF-8: {}", path.to_string_lossy()))?;
    let opts = make_parse_options(std::path::Path::new(&path))?;
    // Leaked once per process invocation; bounded by the single input file size.
    let text: &'static str = Box::leak(text.into_boxed_str());

    if bind_time {
        let (total_rows, checksum, bind_ns) = bind_repeats_timed(opts, text, repeats)?;
        println!("{total_rows} {checksum}");
        eprintln!("bind_ns {bind_ns}");
    } else if repeats == 0 {
        dump_bindings(opts, text)?;
    } else {
        let (total_rows, checksum) = bind_repeats(opts, text, repeats)?;
        println!("{total_rows} {checksum}");
    }
    Ok(())
}

fn main() -> ExitCode {
    #[cfg(all(target_os = "linux", not(miri)))]
    tsrs_core::allocator::init_mimalloc();

    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(RunError::AlreadyReported) => ExitCode::FAILURE,
        Err(RunError::Message(msg)) => {
            eprintln!("tsrs-bind: {msg}");
            ExitCode::FAILURE
        }
    }
}
