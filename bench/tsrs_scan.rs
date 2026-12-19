//! Standalone TSRS scanner benchmark/differential driver.
//!
//! Usage:
//!   tsrs-scan FILE.ts 0         dump one line per non-EOF token: `kind start end`
//!   tsrs-scan FILE.ts REPEATS   scan FILE.ts REPEATS times in-process and print
//!                               `<total_non_eof_tokens> <cumulative_u64_checksum>`
//!
//! Uses standard skip-trivia plain `Scanner::scan()` with no rescans.
//!
//! Arena safety: `tsrs_scanner` allocates computed token values (escaped strings,
//! numeric separators, normalized numbers, `\r`-normalized templates) with
//! `tsrs_core::alloc_str` into the current allocation target. The source file is
//! leaked once (bounded O(file_size)). All scans run inside a scratch `Region`
//! created via `Region::new_scratch`; each repeat checkpoints before scanning,
//! clears `token_value` via `reset_token_state(0)`, and rewinds (or replaces the
//! `Region` and `Scanner` if a repeat crossed a chunk boundary / became
//! non-rewindable). `set_on_error(false)` prevents error vector growth, and
//! `set_text` clears `comment_directives`.

use std::io::{BufWriter, Write};
use std::process::ExitCode;

use tsrs_ast::Kind;
use tsrs_core::arena::Region;
use tsrs_core::{LanguageVariant, arena_checkpoint, arena_rewind, arena_rewindable};
use tsrs_scanner::Scanner;

const SCRATCH_INITIAL_BYTES: usize = 64 * 1024;

#[inline]
fn update_checksum(mut checksum: u64, kind: Kind, start: u32, end: u32) -> u64 {
    checksum = checksum.wrapping_mul(31).wrapping_add(u64::from(kind as i16 as u16));
    checksum = checksum.wrapping_mul(31).wrapping_add(u64::from(start));
    checksum = checksum.wrapping_mul(31).wrapping_add(u64::from(end));
    checksum
}

fn configure_scanner(scanner: &mut Scanner, text: &'static str) {
    scanner.set_text(text);
    scanner.set_language_variant(LanguageVariant::Standard);
    scanner.set_skip_trivia(true);
    scanner.set_on_error(false);
}

fn dump_tokens(text: &'static str) -> std::io::Result<()> {
    let region = Region::new_scratch(SCRATCH_INITIAL_BYTES);
    let scope = region.enter();
    let mut scanner = Scanner::new();
    configure_scanner(&mut scanner, text);

    let stdout = std::io::stdout();
    let mut out = BufWriter::new(stdout.lock());
    loop {
        let tok = scanner.scan();
        if tok == Kind::EndOfFile {
            break;
        }
        writeln!(out, "{} {} {}", tok as i16, scanner.token_start(), scanner.token_end())?;
    }
    out.flush()?;

    // Clear any token_value slice into the scratch region before dropping.
    scanner.reset_token_state(0);
    drop(scanner);
    drop(scope);
    drop(region);
    Ok(())
}

fn scan_repeats(text: &'static str, repeats: u64) -> (u64, u64) {
    let mut region = Region::new_scratch(SCRATCH_INITIAL_BYTES);
    let mut scope = region.enter();
    let mut scanner = Scanner::new();

    let mut total_tokens: u64 = 0;
    let mut checksum: u64 = 0;

    for _ in 0..repeats {
        let cp = arena_checkpoint();
        configure_scanner(&mut scanner, text);
        loop {
            let tok = scanner.scan();
            if tok == Kind::EndOfFile {
                break;
            }
            checksum = update_checksum(checksum, tok, scanner.token_start(), scanner.token_end());
            total_tokens = total_tokens.wrapping_add(1);
        }
        // `token_value` is the only `&'static str` field on `Scanner` that may
        // point into the scratch region; reset it before rewinding or dropping.
        scanner.reset_token_state(0);
        if arena_rewindable(&cp) {
            arena_rewind(cp);
        } else {
            drop(scanner);
            drop(scope);
            drop(region);
            region = Region::new_scratch(SCRATCH_INITIAL_BYTES);
            scope = region.enter();
            scanner = Scanner::new();
        }
    }

    drop(scanner);
    drop(scope);
    drop(region);
    (total_tokens, checksum)
}

fn run() -> Result<(), String> {
    let mut args = std::env::args_os().skip(1);
    let path = args
        .next()
        .ok_or_else(|| "usage: tsrs-scan FILE.ts REPEATS".to_string())?;
    let repeats_arg = args
        .next()
        .ok_or_else(|| "usage: tsrs-scan FILE.ts REPEATS".to_string())?;
    if args.next().is_some() {
        return Err("usage: tsrs-scan FILE.ts REPEATS".to_string());
    }

    let repeats_str = repeats_arg
        .to_str()
        .ok_or_else(|| "REPEATS must be a non-negative integer".to_string())?;
    let repeats: u64 = repeats_str
        .parse()
        .map_err(|_| format!("invalid REPEATS value: {repeats_str}"))?;

    let bytes = std::fs::read(&path)
        .map_err(|err| format!("failed to read {}: {err}", path.to_string_lossy()))?;
    if bytes.len() > u32::MAX as usize {
        return Err(format!("file exceeds u32::MAX bytes: {}", bytes.len()));
    }
    let text = String::from_utf8(bytes)
        .map_err(|_| format!("file is not valid UTF-8: {}", path.to_string_lossy()))?;
    // Leaked once per process invocation; bounded by the single input file size.
    let text: &'static str = Box::leak(text.into_boxed_str());

    if repeats == 0 {
        dump_tokens(text).map_err(|err| format!("stdout write failed: {err}"))?;
    } else {
        let (total_tokens, checksum) = scan_repeats(text, repeats);
        println!("{total_tokens} {checksum}");
    }
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(msg) => {
            eprintln!("tsrs-scan: {msg}");
            ExitCode::FAILURE
        }
    }
}
