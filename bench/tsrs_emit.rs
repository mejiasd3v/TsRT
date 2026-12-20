//! Standalone TSRS JS emitter/printer benchmark and differential driver.
//!
//! Usage:
//!   tsrs-emit FILE.ts                  parse + bind + check + transform + print JS to stdout
//!   tsrs-emit --emit FILE.ts 0         same as `tsrs-emit FILE.ts`
//!   tsrs-emit --emit FILE.ts REPEATS   read FILE.ts once, run REPEATS >= 1 independent fresh
//!                                      parse + bind + check + transform + print + checksum passes
//!                                      in-process (no timer calls), and print:
//!                                      `<total_js_bytes> <checksum>`
//!   tsrs-emit --emit-time FILE.ts REPEATS
//!                                      REPEATS >= 1 only; same stdout as `--emit`, timing only
//!                                      full TS/ES/module transform and JS print to final in-memory
//!                                      output after semantic checks on each fresh file with
//!                                      `std::time::Instant`, printing `emit_ns <total>` on stderr
//!                                      on success only.
//!
//! Uses upstream `tsrs_parser::parse_source_file_embedded` (`ScriptKind::TS`),
//! `tsrs_binder::bind_source_file`, `tsrs_checker::{new_checker, Checker, CheckerSlot}`,
//! `tsrs_transformers::{tstransforms, jsxtransforms, estransforms, moduletransforms, inliners}`,
//! and `tsrs_printer::{new_emit_context, new_printer, new_text_writer}` directly with an isolated
//! minimal single-file `tsrs_checker::Program` implementation (no project discovery, no disk emit,
//! no full lib.*.d.ts loading).
//!
//! Compiler options match `tests/differential.py` (`tsc 7.1.2`):
//!   `--ignoreConfig --strict --target es2026 --module esnext --moduleDetection legacy`
//!   `--newLine lf --skipLibCheck --types ""` plus `no_emit: false`, `no_lib: true`,
//!   `skip_default_lib_check: true`.
//!
//! Minimal global preload:
//!   Same tiny synthetic declaration file (`lib.tsrt-minimal-es2026.d.ts`) as `bench/tsrs_check.rs`,
//!   parsed and bound ONCE at startup in the permanent arena (outside every per-iteration region
//!   and outside `--emit-time`) and marked as a default library so it is neither checked nor emitted.
//!
//! Arena safety:
//!   Each iteration creates a fresh unregistered `Region::new_scratch` entered with
//!   `Region::enter()`, parses, binds, checks, transforms, and prints the user file inside it (no
//!   cross-iteration caching), and drops `checker`, `MinimalProgram`, `scope`, and `region` at the
//!   end of the iteration.
//!
//! Exit codes:
//!   - `0`: success.
//!   - `2`: source binder or semantic diagnostics.
//!          - In `FILE.ts` / `--emit FILE.ts 0`: emits JS bytes to stdout AND sorted/deduped
//!            `<line>:<column> TS<code>\n` lines on stderr (1-based).
//!          - In `--emit FILE.ts N` / `--emit-time FILE.ts N` (`N >= 1`): empty stdout, no
//!            `emit_ns`, sorted/deduped `<line>:<column> TS<code>\n` lines on stderr.
//!   - `1`: invalid CLI (including `--emit-time FILE.ts 0`), IO/UTF-8 error, syntax error,
//!          unsupported construct, or internal error (empty stdout, non-empty stderr, no `emit_ns`).

use std::io::Write;
use std::process::ExitCode;
use std::rc::Rc;
use std::time::Instant;

use rustc_hash::FxHashMap;
use tsrs_ast::{
    self as ast, Diagnostic, Node, SourceFile, SourceFileMetaData, SourceFileParseOptions,
};
use tsrs_checker::{Checker, CheckerSlot, Program};
use tsrs_core::arena::Region;
use tsrs_core::context::Context;
use tsrs_core::tspath::{ExtensionRewrite, Path};
use tsrs_core::{
    CompilerOptions, LanguageVariant, ModuleDetectionKind, ModuleKind, NewLineKind, P,
    ResolutionMode, ScriptKind, ScriptTarget, SourcePos, Tristate,
};
use tsrs_module::symlinks::KnownSymlinks;
use tsrs_module::{ModeAwareCache, ResolvedModule, packagejson};
use tsrs_modulespecifiers::ModuleSpecifierGenerationHost;
use tsrs_printer::{self as printer, PrintHandlers, PrinterOptions};
use tsrs_transformers::{
    ReferenceResolverRef, Resolver, TransformOptions, Transformer, estransforms, inliners,
    jsxtransforms, moduletransforms, tstransforms,
};
use tsrs_tsoptions::outputpaths::OutputPathsHost;
use tsrs_tsoptions::{ParsedCommandLine, SourceOutputAndProjectReference};

#[global_allocator]
static ALLOCATOR: mimalloc_safe::MiMalloc = mimalloc_safe::MiMalloc;

const SCRATCH_INITIAL_BYTES: usize = 64 * 1024;
const USAGE: &str = "usage: tsrs-emit [--conformance-lib] (FILE.ts | --emit FILE.ts REPEATS | --emit-time FILE.ts REPEATS)";

const MINIMAL_LIB_NAME: &str = "/__tsrt_minimal__/lib.tsrt-minimal-es2026.d.ts";
const MINIMAL_LIB_TEXT: &str = "\
interface Object {}
interface Function { readonly length: number; }
interface CallableFunction extends Function {}
interface NewableFunction extends Function {}
interface String {}
interface Boolean {}
interface Number {}
interface RegExp {}
interface IArguments {}
interface Array<T> {
    length: number;
    [n: number]: T;
}
interface Error {}
interface ErrorConstructor {
    isError(error: unknown): error is Error;
}
declare var Error: ErrorConstructor;
";

struct MinimalProgram {
    options: P<CompilerOptions>,
    files: &'static [P<SourceFile>],
    lib_path: Path,
    user_file: P<SourceFile>,
    resolved_modules: FxHashMap<Path, ModeAwareCache<P<ResolvedModule>>>,
    packages_map: FxHashMap<String, bool>,
    symlinks: P<KnownSymlinks>,
    cwd: String,
    common_dir: String,
}

impl MinimalProgram {
    fn new(
        options: P<CompilerOptions>,
        lib_file: P<SourceFile>,
        lib_path: Path,
        user_file: P<SourceFile>,
        symlinks: P<KnownSymlinks>,
        cwd: String,
        common_dir: String,
    ) -> Self {
        let files = tsrs_core::alloc_slice(&[lib_file, user_file]);
        Self {
            options,
            files,
            lib_path,
            user_file,
            resolved_modules: FxHashMap::default(),
            packages_map: FxHashMap::default(),
            symlinks,
            cwd,
            common_dir,
        }
    }
}

impl OutputPathsHost for MinimalProgram {
    fn common_source_directory(&self) -> String {
        self.common_dir.clone()
    }

    fn content_mapper_extension_for_file_name(&self, _file_name: &str) -> String {
        String::new()
    }

    fn content_mapper_extension_rewrites(&self) -> Vec<ExtensionRewrite> {
        Vec::new()
    }

    fn get_current_directory(&self) -> &str {
        &self.cwd
    }

    fn use_case_sensitive_file_names(&self) -> bool {
        true
    }
}

impl ModuleSpecifierGenerationHost for MinimalProgram {
    fn get_symlink_cache(&self) -> P<KnownSymlinks> {
        self.symlinks
    }

    fn get_global_typings_cache_location(&self) -> String {
        String::new()
    }

    fn get_project_reference_from_source(
        &self,
        _path: &Path,
    ) -> Option<P<SourceOutputAndProjectReference>> {
        None
    }

    fn get_redirect_targets(&self, _path: &Path) -> Vec<String> {
        Vec::new()
    }

    fn get_source_of_project_reference_if_output_included(&self, _file: P<SourceFile>) -> String {
        String::new()
    }

    fn file_exists(&self, path: &str) -> bool {
        path == self.user_file.file_name() || path == MINIMAL_LIB_NAME
    }

    fn get_nearest_ancestor_directory_with_package_json(&self, _dirname: &str) -> String {
        String::new()
    }

    fn get_package_json_info(&self, _pkg_json_path: &str) -> Option<P<packagejson::InfoCacheEntry>> {
        None
    }

    fn get_default_resolution_mode_for_file(&self, _file: P<SourceFile>) -> ResolutionMode {
        ResolutionMode::NONE
    }

    fn get_resolved_module_from_module_specifier(
        &self,
        _file: P<SourceFile>,
        _module_specifier: P<Node>,
    ) -> Option<P<ResolvedModule>> {
        None
    }

    fn get_mode_for_usage_location(
        &self,
        _file: P<SourceFile>,
        _module_specifier: P<Node>,
    ) -> ResolutionMode {
        ResolutionMode::NONE
    }
}

impl Program for MinimalProgram {
    fn options(&self) -> P<CompilerOptions> {
        self.options
    }

    fn source_files(&self) -> &'static [P<SourceFile>] {
        self.files
    }

    fn bind_source_files(&self) {
        // Both the preloaded minimal lib and the per-iteration user file are bound before
        // `new_checker` is invoked.
    }

    fn file_exists(&self, file_name: &str) -> bool {
        file_name == self.user_file.file_name() || file_name == MINIMAL_LIB_NAME
    }

    fn get_source_file(&self, file_name: &str) -> Option<P<SourceFile>> {
        if file_name == self.user_file.file_name() {
            Some(self.user_file)
        } else if file_name == MINIMAL_LIB_NAME {
            Some(self.files[0])
        } else {
            None
        }
    }

    fn get_source_file_for_resolved_module(&self, file_name: &str) -> Option<P<SourceFile>> {
        self.get_source_file(file_name)
    }

    fn get_emit_module_format_of_file(&self, _source_file: P<SourceFile>) -> ModuleKind {
        ModuleKind::ES_NEXT
    }

    fn get_emit_syntax_for_usage_location(
        &self,
        _source_file: P<SourceFile>,
        _usage_location: P<Node>,
    ) -> ResolutionMode {
        ResolutionMode::NONE
    }

    fn get_implied_node_format_for_emit(&self, _source_file: P<SourceFile>) -> ModuleKind {
        ModuleKind::ES_NEXT
    }

    fn get_resolved_module(
        &self,
        _current_source_file: P<SourceFile>,
        _module_reference: &str,
        _mode: ResolutionMode,
    ) -> Option<P<ResolvedModule>> {
        None
    }

    fn get_resolved_modules(&self) -> &FxHashMap<Path, ModeAwareCache<P<ResolvedModule>>> {
        &self.resolved_modules
    }

    fn get_packages_map(&self) -> &FxHashMap<String, bool> {
        &self.packages_map
    }

    fn get_source_file_meta_data(&self, _path: &Path) -> SourceFileMetaData {
        SourceFileMetaData::default()
    }

    fn get_jsx_runtime_import_specifier(&self, _path: &Path) -> (String, Option<P<Node>>) {
        (String::new(), None)
    }

    fn get_import_helpers_import_specifier(&self, _path: &Path) -> Option<P<Node>> {
        None
    }

    fn source_file_may_be_emitted(&self, source_file: P<SourceFile>, _force_dts_emit: bool) -> bool {
        !source_file.is_declaration_file()
    }

    fn is_source_file_default_library(&self, path: &Path) -> bool {
        *path == self.lib_path
    }

    fn get_project_reference_from_output_dts(
        &self,
        _path: &Path,
    ) -> Option<P<SourceOutputAndProjectReference>> {
        None
    }

    fn get_project_reference_from_source(
        &self,
        _path: &Path,
    ) -> Option<P<SourceOutputAndProjectReference>> {
        None
    }

    fn get_redirect_for_resolution(&self, _file: P<SourceFile>) -> Option<P<ParsedCommandLine>> {
        None
    }

    fn common_source_directory(&self) -> String {
        self.common_dir.clone()
    }

    fn use_case_sensitive_file_names(&self) -> bool {
        true
    }

    fn get_current_directory(&self) -> String {
        self.cwd.clone()
    }

    fn get_default_resolution_mode_for_file(&self, _file: P<SourceFile>) -> ResolutionMode {
        ResolutionMode::NONE
    }

    fn get_mode_for_usage_location(
        &self,
        _file: P<SourceFile>,
        _module_specifier: P<Node>,
    ) -> ResolutionMode {
        ResolutionMode::NONE
    }

    fn as_module_specifier_generation_host(&self) -> &dyn ModuleSpecifierGenerationHost {
        self
    }
}

#[inline]
fn update_checksum(checksum: &mut u64, bytes: &[u8]) {
    let mut h = *checksum;
    for &b in bytes {
        h = h.wrapping_mul(31).wrapping_add(u64::from(b));
    }
    *checksum = h;
}

fn make_compiler_options() -> P<CompilerOptions> {
    P::new(CompilerOptions {
        ignore_config: Tristate::True,
        strict: Tristate::True,
        target: ScriptTarget::ES2026,
        module: ModuleKind::ES_NEXT,
        module_detection: ModuleDetectionKind::Legacy,
        new_line: NewLineKind::LF,
        no_emit: Tristate::False,
        no_lib: Tristate::True,
        skip_lib_check: Tristate::True,
        skip_default_lib_check: Tristate::True,
        types: Some(Vec::new()),
        ..CompilerOptions::default()
    })
}

fn preload_minimal_lib(conformance_lib: bool) -> Result<(P<SourceFile>, Path), String> {
    let (name, text): (&str, &'static str) = if conformance_lib {
        let combined = format!("{MINIMAL_LIB_TEXT}\n{}", include_str!("tsrs_iterable_lib.d.ts"));
        // Embedded file text lives for the single adapter process.
        ("/__tsrt_minimal__/lib.tsrt-iterable-es2026.d.ts", Box::leak(combined.into_boxed_str()))
    } else {
        (MINIMAL_LIB_NAME, MINIMAL_LIB_TEXT)
    };
    let lib_path = Path::new(name.to_string());
    let opts = SourceFileParseOptions {
        path: lib_path.clone(),
        file_name: name.to_string(),
        ..SourceFileParseOptions::default()
    };
    let lib_file = tsrs_parser::parse_source_file_embedded(opts, text, ScriptKind::TS);
    if !lib_file.diagnostics().is_empty() {
        return Err("internal error: minimal lib failed to parse".to_string());
    }
    tsrs_binder::bind_source_file(lib_file);
    if !lib_file.bind_diagnostics().is_empty() {
        return Err("internal error: minimal lib failed to bind".to_string());
    }
    Ok((lib_file, lib_path))
}

fn make_parse_options(path: &std::path::Path) -> Result<(SourceFileParseOptions, String), String> {
    let abs = std::path::absolute(path)
        .map_err(|err| format!("failed to resolve {}: {err}", path.display()))?;
    let file_name = tsrs_core::tspath::normalize_path(&abs.to_string_lossy());
    let common_dir = tsrs_core::tspath::get_directory_path(&file_name);
    let opts = SourceFileParseOptions {
        path: Path::new(file_name.clone()),
        file_name,
        ..SourceFileParseOptions::default()
    };
    Ok((opts, common_dir))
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
            "tsrs-emit: syntax error TS{} [{pos}..{end}]: {localized}",
            diag.code()
        );
    }
    Some(msg)
}

fn format_semantic_diagnostics(
    file: P<SourceFile>,
    diags: Vec<P<Diagnostic>>,
) -> Result<Option<String>, String> {
    if diags.is_empty() {
        return Ok(None);
    }

    let line_starts = file.ecma_line_map();
    let text = file.text();
    let mut entries: Vec<(usize, u32, u32)> = Vec::with_capacity(diags.len());
    for diag in diags {
        let code = u32::try_from(diag.code()).map_err(|_| {
            format!(
                "diagnostic missing valid unsigned code (code={}): {}",
                diag.code(),
                diag.localize()
            )
        })?;
        let pos = diag.pos().ok_or_else(|| {
            format!(
                "diagnostic TS{code} missing source position: {}",
                diag.localize()
            )
        })?;
        let (line0, byte_col) = tsrs_core::position_to_line_and_byte_offset(pos, line_starts);
        // CLI diagnostics exclude a leading BOM. The parser sees the original bytes.
        let line_start = if line0 == 0 && text.starts_with('\u{feff}') {
            '\u{feff}'.len_utf8()
        } else {
            line_starts[line0] as usize
        };
        let col0 = if text.is_ascii() {
            byte_col
        } else {
            let end = (pos as usize).min(text.len());
            let start = line_start.min(end);
            tsrs_core::utf16_len_bytes(&text.as_bytes()[start..end])
        };
        entries.push((line0 + 1, col0 + 1, code));
    }

    entries.sort_unstable();
    entries.dedup();

    let mut out = String::new();
    for (line, col, code) in entries {
        use std::fmt::Write as _;
        let _ = writeln!(out, "{line}:{col} TS{code}");
    }
    Ok(Some(out))
}

fn get_module_transformer(opts: &TransformOptions) -> Option<P<Transformer>> {
    match opts.compiler_options.get_emit_module_kind() {
        ModuleKind::PRESERVE => moduletransforms::new_es_module_transformer(opts),
        ModuleKind::ES_NEXT
        | ModuleKind::ES2022
        | ModuleKind::ES2020
        | ModuleKind::ES2015
        | ModuleKind::NODE20
        | ModuleKind::NODE18
        | ModuleKind::NODE16
        | ModuleKind::NODE_NEXT
        | ModuleKind::COMMON_JS => moduletransforms::new_implied_module_transformer(opts),
        _ => moduletransforms::new_common_js_module_transformer(opts),
    }
}

/// Mirror `tsrs_compiler::emitter::get_script_transformers` directly without invoking disk emit.
fn get_script_transformers(
    emit_context: P<printer::EmitContext>,
    options: P<CompilerOptions>,
    emit_resolver: Resolver,
    source_file: P<SourceFile>,
) -> Vec<P<Transformer>> {
    let mut tx: Vec<P<Transformer>> = Vec::new();

    let import_elision_enabled = !options.verbatim_module_syntax.is_true()
        && !ast::is_in_js_file(Some(source_file.as_node()));
    let jsx_transform_enabled = options.get_jsx_transform_enabled()
        && source_file.language_variant.get() == LanguageVariant::JSX;

    let reference_resolver = if import_elision_enabled
        || jsx_transform_enabled
        || !options.get_isolated_modules()
        || options.emit_decorator_metadata.is_true()
    {
        ReferenceResolverRef::Emit(emit_resolver)
    } else {
        ReferenceResolverRef::Plain(tsrs_binder::new_reference_resolver(
            options,
            tsrs_binder::ReferenceResolverHooks::<()>::default(),
        ))
    };

    let opts = TransformOptions {
        context: emit_context,
        compiler_options: options,
        resolver: reference_resolver,
        emit_resolver: Some(emit_resolver),
        get_emit_module_format_of_file: Rc::new(|_file| ModuleKind::ES_NEXT),
        content_mapper_extension_rewrites: Vec::new(),
        content_mapper_extension_for_file_name: None,
        use_case_sensitive_file_names: true,
    };

    if options.emit_decorator_metadata.is_true() {
        tx.extend(tstransforms::new_metadata_transformer(&opts));
    }

    tx.extend(tstransforms::new_type_eraser_transformer(&opts));

    if import_elision_enabled {
        tx.extend(tstransforms::new_import_elision_transformer(&opts));
    }

    tx.extend(tstransforms::new_runtime_syntax_transformer(&opts));

    if options.experimental_decorators.is_true() {
        tx.extend(tstransforms::new_legacy_decorators_transformer(&opts));
    }

    if jsx_transform_enabled {
        tx.extend(jsxtransforms::new_jsx_transformer(&opts));
    }

    if let Some(downleveler) = estransforms::get_es_transformer(&opts) {
        tx.push(downleveler);
    }

    tx.extend(estransforms::new_use_strict_transformer(&opts));

    tx.extend(get_module_transformer(&opts));

    if !options.get_isolated_modules() {
        tx.extend(inliners::new_const_enum_inlining_transformer(&opts));
    }

    tx
}

fn transform_and_print(
    options: P<CompilerOptions>,
    checker: &mut Checker,
    source_file: P<SourceFile>,
) -> String {
    let emit_context = printer::new_emit_context();
    let emit_resolver = checker.new_emit_resolver(emit_context);
    let checker_slot = P::new(CheckerSlot::default());
    let resolver = Resolver::new(emit_resolver, checker_slot);

    let transformed = checker_slot.lend(checker, || {
        ast::with_subtree_facts_cache(|| {
            get_script_transformers(emit_context, options, resolver, source_file)
                .into_iter()
                .fold(source_file, |file, transformer| transformer.transform_source_file(file))
        })
    });

    let printer_options = PrinterOptions {
        remove_comments: options.remove_comments.is_true(),
        new_line: options.new_line,
        no_emit_helpers: options.no_emit_helpers.is_true(),
        source_map: options.source_map.is_true(),
        inline_source_map: options.inline_source_map.is_true(),
        inline_sources: options.inline_sources.is_true(),
        target: options.target,
        ..Default::default()
    };

    let mut pr = printer::new_printer(printer_options, PrintHandlers::default(), Some(emit_context));
    let mut writer = printer::new_text_writer(options.new_line.get_new_line_character(), 0);
    pr.write(transformed.as_node(), Some(transformed), &mut *writer, None);
    // Match `tsrs_compiler::emitter::print_source_file` trailing newline behavior.
    writer.write_line();
    let js = writer.take_string();
    emit_context.reset();
    js
}

enum RunError {
    Message(String),
    Semantic(String),
    AlreadyReported,
}

impl From<String> for RunError {
    fn from(msg: String) -> Self {
        Self::Message(msg)
    }
}

struct SharedEnv {
    options: P<CompilerOptions>,
    lib_file: P<SourceFile>,
    lib_path: Path,
    symlinks: P<KnownSymlinks>,
    cwd: String,
    common_dir: String,
    ctx: Context,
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
    Ok(file)
}

fn run_one_iteration(
    env: &SharedEnv,
    base_opts: SourceFileParseOptions,
    text: &'static str,
    emit_on_semantic_error: bool,
    time_emit: bool,
    consume_js: impl FnOnce(&str) -> Result<(), String>,
) -> Result<(Option<String>, Option<u64>), RunError> {
    let region = Region::new_scratch(SCRATCH_INITIAL_BYTES);
    let scope = region.enter();
    let result = (|| -> Result<(Option<String>, Option<u64>), RunError> {
        let file = parse_and_bind(base_opts, text)?;
        let program = MinimalProgram::new(
            env.options,
            env.lib_file,
            env.lib_path.clone(),
            file,
            env.symlinks,
            env.cwd.clone(),
            env.common_dir.clone(),
        );
        let prog_ref: &'static dyn Program =
            // SAFETY: `checker` is created and dropped strictly before `program` is dropped at the
            // end of this closure.
            unsafe { std::mem::transmute::<&dyn Program, &'static dyn Program>(&program) };

        let mut checker = tsrs_checker::new_checker(prog_ref);
        let check_diags = checker.get_diagnostics_exported(&env.ctx, file);

        let mut all_diags = file.bind_diagnostics().to_vec();
        all_diags.extend(check_diags);
        let semantic_msg = format_semantic_diagnostics(file, all_diags).map_err(RunError::Message)?;
        if semantic_msg.is_some() && !emit_on_semantic_error {
            drop(checker);
            return Ok((semantic_msg, None));
        }

        let (js, emit_ns) = if time_emit {
            let t0 = Instant::now();
            let js = transform_and_print(env.options, &mut checker, file);
            let elapsed = t0.elapsed();
            let ns = elapsed
                .as_secs()
                .checked_mul(1_000_000_000)
                .and_then(|s| s.checked_add(u64::from(elapsed.subsec_nanos())))
                .ok_or_else(|| {
                    RunError::Message("emit elapsed nanoseconds overflowed u64".to_string())
                })?;
            (js, Some(ns))
        } else {
            let js = transform_and_print(env.options, &mut checker, file);
            (js, None)
        };

        drop(checker);
        consume_js(&js).map_err(RunError::Message)?;
        Ok((semantic_msg, emit_ns))
    })();
    drop(scope);
    drop(region);
    result
}

fn emit_once(env: &SharedEnv, opts: SourceFileParseOptions, text: &'static str) -> Result<(), RunError> {
    let stdout = std::io::stdout();
    let (semantic_msg, _) = run_one_iteration(env, opts, text, true, false, |js| {
        let mut out = stdout.lock();
        out.write_all(js.as_bytes())
            .map_err(|err| format!("stdout write failed: {err}"))?;
        out.flush()
            .map_err(|err| format!("stdout write failed: {err}"))
    })?;
    if let Some(msg) = semantic_msg {
        return Err(RunError::Semantic(msg));
    }
    Ok(())
}

fn emit_repeats(
    env: &SharedEnv,
    base_opts: SourceFileParseOptions,
    text: &'static str,
    repeats: u64,
    time_emit: bool,
) -> Result<(u64, u64, Option<u64>), RunError> {
    let mut total_js_bytes: u64 = 0;
    let mut checksum: u64 = 0;
    let mut total_emit_ns: u64 = 0;

    for _ in 0..repeats {
        let (semantic_msg, emit_ns) =
            run_one_iteration(env, base_opts.clone(), text, false, time_emit, |js| {
                let bytes = js.as_bytes();
                total_js_bytes = total_js_bytes
                    .checked_add(bytes.len() as u64)
                    .ok_or_else(|| "total_js_bytes overflowed u64".to_string())?;
                update_checksum(&mut checksum, bytes);
                Ok(())
            })?;
        if let Some(msg) = semantic_msg {
            return Err(RunError::Semantic(msg));
        }
        if let Some(ns) = emit_ns {
            total_emit_ns = total_emit_ns.checked_add(ns).ok_or_else(|| {
                RunError::Message("accumulated emit_ns overflowed u64".to_string())
            })?;
        }
    }

    if time_emit {
        if total_emit_ns == 0 {
            return Err(RunError::Message(
                "emit_ns measured 0; expected positive monotonic elapsed nanoseconds".to_string(),
            ));
        }
        Ok((total_js_bytes, checksum, Some(total_emit_ns)))
    } else {
        Ok((total_js_bytes, checksum, None))
    }
}

fn parse_repeats(arg: &std::ffi::OsStr) -> Result<u64, String> {
    let s = arg
        .to_str()
        .ok_or_else(|| "REPEATS must be a non-negative integer".to_string())?;
    if s.is_empty() || !s.bytes().all(|b| b.is_ascii_digit()) {
        return Err(format!("invalid REPEATS value: {s}"));
    }
    s.parse::<u64>()
        .map_err(|_| format!("invalid REPEATS value: {s}"))
}

enum EmitMode {
    WriteJs,
    Bench { repeats: u64 },
    BenchTime { repeats: u64 },
}

fn parse_cli(args: &[std::ffi::OsString]) -> Result<(EmitMode, std::ffi::OsString), String> {
    match args {
        [path] => {
            let s = path
                .to_str()
                .ok_or_else(|| USAGE.to_string())?;
            if s.starts_with('-') || !s.ends_with(".ts") {
                return Err(USAGE.to_string());
            }
            Ok((EmitMode::WriteJs, path.clone()))
        }
        [flag, path, repeats_arg] if flag == "--emit" => {
            let repeats = parse_repeats(repeats_arg)?;
            if repeats == 0 {
                Ok((EmitMode::WriteJs, path.clone()))
            } else {
                Ok((EmitMode::Bench { repeats }, path.clone()))
            }
        }
        [flag, path, repeats_arg] if flag == "--emit-time" => {
            let repeats = parse_repeats(repeats_arg)?;
            if repeats == 0 {
                return Err("--emit-time requires REPEATS >= 1".to_string());
            }
            Ok((EmitMode::BenchTime { repeats }, path.clone()))
        }
        _ => Err(USAGE.to_string()),
    }
}

fn run() -> Result<(), RunError> {
    let mut args = std::env::args_os().skip(1).peekable();
    let conformance_lib = args.next_if(|arg| arg == "--conformance-lib").is_some();
    let args: Vec<std::ffi::OsString> = args.collect();
    let (mode, path) = parse_cli(&args)?;

    let bytes = std::fs::read(&path)
        .map_err(|err| format!("failed to read {}: {err}", path.to_string_lossy()))?;
    if bytes.len() > SourcePos::MAX as usize {
        return Err(format!("file exceeds SourcePos::MAX bytes: {}", bytes.len()).into());
    }
    let text = String::from_utf8(bytes)
        .map_err(|_| format!("file is not valid UTF-8: {}", path.to_string_lossy()))?;
    let (opts, common_dir) = make_parse_options(std::path::Path::new(&path))?;
    // Leaked once per process invocation; bounded by the single input file size.
    let text: &'static str = Box::leak(text.into_boxed_str());

    let cwd = std::env::current_dir()
        .map_err(|err| format!("failed to determine current directory: {err}"))?;
    let cwd = tsrs_core::tspath::normalize_path(&cwd.to_string_lossy());
    let options = make_compiler_options();
    let (lib_file, lib_path) = preload_minimal_lib(conformance_lib).map_err(RunError::Message)?;
    let symlinks = P::new(KnownSymlinks::default());
    let env = SharedEnv {
        options,
        lib_file,
        lib_path,
        symlinks,
        cwd,
        common_dir,
        ctx: Context::default(),
    };

    match mode {
        EmitMode::WriteJs => emit_once(&env, opts, text)?,
        EmitMode::Bench { repeats } => {
            let (total_js_bytes, checksum, _) = emit_repeats(&env, opts, text, repeats, false)?;
            println!("{total_js_bytes} {checksum}");
        }
        EmitMode::BenchTime { repeats } => {
            let (total_js_bytes, checksum, emit_ns) = emit_repeats(&env, opts, text, repeats, true)?;
            println!("{total_js_bytes} {checksum}");
            eprintln!("emit_ns {}", emit_ns.unwrap());
        }
    }
    Ok(())
}

fn main() -> ExitCode {
    #[cfg(all(target_os = "linux", not(miri)))]
    tsrs_core::allocator::init_mimalloc();

    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(RunError::Semantic(msg)) => {
            eprint!("{msg}");
            ExitCode::from(2)
        }
        Err(RunError::AlreadyReported) => ExitCode::FAILURE,
        Err(RunError::Message(msg)) => {
            eprintln!("tsrs-emit: {msg}");
            ExitCode::FAILURE
        }
    }
}
