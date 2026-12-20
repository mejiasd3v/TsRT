//! Standalone TSRS type-checker benchmark/differential driver.
//!
//! Usage:
//!   tsrs-check FILE.ts 0              dump one line per named declaration in AST preorder:
//!                                     `declaration_kind name_pos name_end type_tag`
//!   tsrs-check FILE.ts REPEATS        read FILE.ts once, run REPEATS independent fresh
//!                                     parse + bind + type-check + observe/checksum passes
//!                                     in-process (no timer calls), and print:
//!                                     `<total_rows> <checksum>`
//!   tsrs-check --check-time FILE.ts REPEATS
//!                                     REPEATS >= 1 only; same stdout as normal mode, timing
//!                                     only fresh checker setup (`new_checker`) and full-source
//!                                     type checking / diagnostics (`get_diagnostics_exported`)
//!                                     on an already parsed, bound program with
//!                                     `std::time::Instant`, printing `check_ns <total>` on
//!                                     stderr on success only.
//!
//! Uses upstream `tsrs_parser::parse_source_file_embedded` (`ScriptKind::TS`),
//! `tsrs_binder::bind_source_file`, and `tsrs_checker::{new_checker, Checker}` directly
//! with an isolated minimal single-file `tsrs_checker::Program` implementation (no project
//! discovery, no emit, no full lib.*.d.ts loading).
//!
//! Strict compiler options match `tests/differential.py` (`tsc 7.1.2`):
//!   `--ignoreConfig --strict --target es2026 --module esnext --moduleDetection legacy`
//!   `--newLine lf --skipLibCheck --types ""` plus `no_emit: true`, `no_lib: true`,
//!   `skip_default_lib_check: true`.
//!
//! Minimal global preload:
//!   A tiny synthetic declaration file (`lib.tsrt-minimal-es2026.d.ts`) defining the 10
//!   global interface types requested by `tsrs_checker::initialize_checker` (`Object`,
//!   `Function` with `readonly length: number` so primitives are not assignable to `Function`
//!   and `TS2349` fires accurately, `CallableFunction`, `NewableFunction`, `String`, `Boolean`,
//!   `Number`, `RegExp`, `IArguments`, `Array<T>`) plus ES2026 `Error` / `ErrorConstructor`
//!   (`isError(error: unknown): error is Error;`) is parsed and bound ONCE at startup in the
//!   permanent arena (outside every per-iteration region and outside `--check-time`) and marked
//!   as a default library so it is never type-checked itself. This avoids allocating 10 bogus
//!   `TS2318` global diagnostics inside `new_checker`, supports ES2026 `Error.isError(...)`,
//!   and avoids pulling in `lib.es5.d.ts` or `lib.dom.d.ts` (no `eval`, `arguments`, or DOM
//!   globals).
//!
//! Type observation (normal mode & checksum):
//!   Covers named `FunctionDeclaration`, `Parameter`, and `VariableDeclaration` nodes in AST
//!   preorder (`Node::for_each_child_static`), skipping method signature parameters,
//!   binding-pattern names, and missing names.
//!   - `VariableDeclaration` / `Parameter`: `checker.get_type_of_symbol_exported(symbol)`.
//!   - `FunctionDeclaration`: return type of the single call signature of the symbol's type.
//!   Literal types are normalized to their primitive family for observation only:
//!     1=number, 2=string, 3=boolean, 4=void, 5=any, 6=undefined, 7=never, 8=unknown, 9=null,
//!     10=object (record types, including instantiated interfaces, with no call, construct,
//!     or index signatures), 11=array (`Array<T>` via `is_array_type_exported`),
//!     12=union (other than `boolean`), 13=type parameter, 14=fixed mutable tuple.
//!   Any other type (intersections, optional/rest/readonly tuples, mapped/class types, functions/constructors,
//!   index-signature types, `object` keyword, enums, symbols,
//!   bigints, error types, overloaded/zero-signature functions, etc.) fails clearly with exit 1.
//!
//! Arena safety:
//!   Each iteration creates a fresh unregistered `Region::new_scratch` entered with
//!   `Region::enter()`, parses and binds the user file inside it, creates a fresh
//!   `MinimalProgram` and `Box<Checker>` (no cross-iteration caching), and drops
//!   `checker`, `MinimalProgram`, `scope`, and `region` at the end of the iteration.
//!
//! Exit codes:
//!   - `0`: success.
//!   - `2`: source binder or semantic diagnostics (empty stdout, sorted/deduped
//!          `TS<code> <line> <column>\n` lines on stderr, 1-based line and column, no
//!          `check_ns`).
//!   - `1`: invalid CLI, IO/UTF-8 error, syntax error, unsupported type projection, or
//!          internal error (empty stdout, non-empty stderr, no `check_ns`).

use std::io::{BufWriter, Write};
use std::process::ExitCode;
use std::time::Instant;

use rustc_hash::FxHashMap;
use tsrs_ast::{
    Diagnostic, Kind, Node, SourceFile, SourceFileMetaData, SourceFileParseOptions,
};
use tsrs_checker::{Checker, ElementFlags, ObjectFlags, Program, SignatureKind, Type, TypeFlags};
use tsrs_core::arena::Region;
use tsrs_core::context::Context;
use tsrs_core::tspath::{ExtensionRewrite, Path};
use tsrs_core::{
    CompilerOptions, ModuleDetectionKind, ModuleKind, NewLineKind, P, ResolutionMode, ScriptKind,
    ScriptTarget, SourcePos, TextPos, Tristate,
};
use tsrs_module::symlinks::KnownSymlinks;
use tsrs_module::{ModeAwareCache, ResolvedModule, packagejson};
use tsrs_modulespecifiers::ModuleSpecifierGenerationHost;
use tsrs_tsoptions::outputpaths::OutputPathsHost;
use tsrs_tsoptions::{ParsedCommandLine, SourceOutputAndProjectReference};

#[global_allocator]
static ALLOCATOR: mimalloc_safe::MiMalloc = mimalloc_safe::MiMalloc;

const SCRATCH_INITIAL_BYTES: usize = 64 * 1024;
const USAGE: &str = "usage: tsrs-check [--conformance-lib] [--check-time] FILE.ts REPEATS";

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

#[derive(Clone, Copy)]
struct CheckRow {
    decl_kind: Kind,
    name_pos: u32,
    name_end: u32,
    type_tag: u8,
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
fn update_checksum(checksum: &mut u64, row: CheckRow) {
    push_field(checksum, u64::from(row.decl_kind as i16 as u16));
    push_field(checksum, u64::from(row.name_pos));
    push_field(checksum, u64::from(row.name_end));
    push_field(checksum, u64::from(row.type_tag));
}

fn make_compiler_options() -> P<CompilerOptions> {
    P::new(CompilerOptions {
        ignore_config: Tristate::True,
        strict: Tristate::True,
        target: ScriptTarget::ES2026,
        module: ModuleKind::ES_NEXT,
        module_detection: ModuleDetectionKind::Legacy,
        new_line: NewLineKind::LF,
        no_emit: Tristate::True,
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
            "tsrs-check: syntax error TS{} [{pos}..{end}]: {localized}",
            diag.code()
        );
    }
    Some(msg)
}

fn format_semantic_diagnostics(
    file: P<SourceFile>,
    mut diags: Vec<P<Diagnostic>>,
) -> Result<Option<String>, String> {
    // Match `filter_no_emit_semantic_diagnostics` for `no_emit: true`.
    diags.retain(|d| !d.skipped_on_no_emit());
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
        // CLI diagnostics exclude a leading BOM. Row spans use the original bytes.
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
        let _ = writeln!(out, "TS{code} {line} {col}");
    }
    Ok(Some(out))
}

fn project_type_tag(checker: &mut Checker, ty: P<Type>, conformance_lib: bool) -> Result<u8, String> {
    let flags = ty.flags();
    if flags.intersects(TypeFlags::Enum | TypeFlags::EnumLiteral) {
        return Err(format!("unsupported enum type projection for {flags:?}"));
    }
    if flags.intersects(TypeFlags::Number | TypeFlags::NumberLiteral) {
        return Ok(1);
    }
    if flags.intersects(TypeFlags::String | TypeFlags::StringLiteral) {
        return Ok(2);
    }
    if flags.intersects(TypeFlags::Boolean | TypeFlags::BooleanLiteral) {
        return Ok(3);
    }
    if flags.intersects(TypeFlags::Void) {
        return Ok(4);
    }
    if flags.intersects(TypeFlags::Any) {
        let intrinsic = ty.as_intrinsic_type().intrinsic_name();
        if intrinsic != "any" || ty.alias().is_some() {
            return Err(format!(
                "internal '{intrinsic}' type encountered during type projection"
            ));
        }
        return Ok(5);
    }
    if flags.intersects(TypeFlags::Undefined) {
        return Ok(6);
    }
    if flags.intersects(TypeFlags::Never) {
        return Ok(7);
    }
    if flags.intersects(TypeFlags::Unknown) {
        return Ok(8);
    }
    if flags.intersects(TypeFlags::Null) {
        return Ok(9);
    }
    if flags == TypeFlags::TypeParameter {
        return Ok(13);
    }
    if flags == TypeFlags::Object {
        if ty.is_tuple_type() {
            let tuple = ty.target().unwrap().as_tuple_type();
            if tuple.is_readonly() || tuple.combined_flags().intersects(ElementFlags::NonRequired) {
                return Err("unsupported readonly or variable-length tuple projection".to_string());
            }
            return Ok(14);
        }
        if checker.is_array_type_exported(ty) {
            return Ok(11);
        }
        let obj_flags = ty.object_flags();
        let is_interface_instance = obj_flags.contains(ObjectFlags::Reference)
            && ty.target().is_some_and(|target| {
                target != ty
                    && target.object_flags().contains(ObjectFlags::Interface)
                    && !target.object_flags().intersects(ObjectFlags::Class | ObjectFlags::Tuple)
            });
        // A nongeneric interface extending a generic base can be its own
        // reference target. Its synthesized `this` is not a type argument.
        let is_nongeneric_interface = obj_flags.contains(ObjectFlags::Interface)
            && ty.as_interface_type().type_parameters().is_empty();
        let is_record = obj_flags.contains(ObjectFlags::Anonymous)
            && !obj_flags.contains(ObjectFlags::Reference);
        let forbidden = ObjectFlags::Class
            | ObjectFlags::Tuple
            | ObjectFlags::Mapped
            | ObjectFlags::Instantiated
            | ObjectFlags::EvolvingArray
            | ObjectFlags::ObjectLiteralPatternWithComputedProperties
            | ObjectFlags::ReverseMapped
            | ObjectFlags::JsxAttributes
            | ObjectFlags::JSLiteral
            | ObjectFlags::ArrayLiteral
            | ObjectFlags::ContainsSpread
            | ObjectFlags::ObjectRestType
            | ObjectFlags::InstantiationExpressionType
            | ObjectFlags::SingleSignatureType
            | ObjectFlags::IsClassInstanceClone;
        if (is_interface_instance || is_nongeneric_interface || is_record)
            && !obj_flags.intersects(forbidden)
        {
            let call_sigs = checker.get_signatures_of_type_exported(ty, SignatureKind::Call);
            let ctor_sigs = checker.get_signatures_of_type_exported(ty, SignatureKind::Construct);
            let index_infos = checker.get_index_infos_of_type(ty);
            if ctor_sigs.is_empty() && index_infos.is_empty() {
                if call_sigs.is_empty() {
                    return Ok(10);
                }
                // A function type has a callable tag in TsRT's declaration
                // projection. Keep mixed record and callable types distinct.
                if conformance_lib && is_record && call_sigs.len() == 1
                    && call_sigs[0].declaration().is_some_and(|declaration| {
                        matches!(declaration.kind(), Kind::FunctionType | Kind::ArrowFunction | Kind::FunctionExpression)
                    })
                    && checker.get_properties_of_type_exported(ty).is_empty()
                {
                    return Ok(15);
                }
            }
        }
        return Err(format!(
            "unsupported object type projection for {flags:?} ({obj_flags:?})"
        ));
    }
    if flags.intersects(TypeFlags::Union) && !flags.intersects(TypeFlags::Intersection) {
        if ty == checker.boolean_type {
            return Ok(3);
        }
        let members = ty.types();
        if !members.is_empty()
            && members
                .iter()
                .all(|m| m.flags().intersects(TypeFlags::Boolean | TypeFlags::BooleanLiteral))
        {
            return Ok(3);
        }
        if members.len() >= 2 {
            for &member in members {
                project_type_tag(checker, member, conformance_lib)?;
            }
            return Ok(12);
        }
    }
    Err(format!("unsupported type projection for {flags:?}"))
}

fn extract_row(checker: &mut Checker, node: P<Node>, conformance_lib: bool) -> Result<Option<CheckRow>, String> {
    let decl_kind = node.kind();
    match decl_kind {
        Kind::FunctionDeclaration | Kind::Parameter | Kind::VariableDeclaration => {}
        _ => return Ok(None),
    }
    if decl_kind == Kind::Parameter
        && node.parent().is_some_and(|parent| parent.kind() == Kind::MethodSignature)
    {
        return Ok(None);
    }

    let Some(name_node) = node.name() else {
        return Ok(None);
    };
    if tsrs_ast::is_binding_pattern(name_node) {
        return Ok(None);
    }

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

    let ty = if decl_kind == Kind::FunctionDeclaration {
        let fn_type = checker.get_type_of_symbol_exported(symbol);
        let sigs = checker.get_signatures_of_type_exported(fn_type, SignatureKind::Call);
        if sigs.len() != 1 {
            return Err(format!(
                "unsupported FunctionDeclaration call signature count {} at {}..{}",
                sigs.len(),
                pos_value(name_node.pos()),
                pos_value(name_node.end())
            ));
        }
        checker.get_return_type_of_signature_exported(sigs[0])
    } else {
        checker.get_type_of_symbol_exported(symbol)
    };

    let type_tag = project_type_tag(checker, ty, conformance_lib).map_err(|reason| {
        format!(
            "{reason} on {:?} at {}..{}",
            decl_kind,
            pos_value(name_node.pos()),
            pos_value(name_node.end())
        )
    })?;

    Ok(Some(CheckRow {
        decl_kind,
        name_pos: pos_value(name_node.pos()),
        name_end: pos_value(name_node.end()),
        type_tag,
    }))
}

fn walk_and_observe(
    checker: &mut Checker,
    node: P<Node>,
    conformance_lib: bool,
    emit: &mut impl FnMut(CheckRow) -> Result<(), String>,
) -> Result<(), String> {
    if let Some(row) = extract_row(checker, node, conformance_lib)? {
        emit(row)?;
    }
    let mut err: Option<String> = None;
    node.for_each_child_static(&mut |child| {
        if let Err(e) = walk_and_observe(checker, child, conformance_lib, emit) {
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
    conformance_lib: bool,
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
    observe: impl FnOnce(&mut Checker, P<SourceFile>) -> Result<(), String>,
    time_check: bool,
) -> Result<Option<u64>, RunError> {
    let region = Region::new_scratch(SCRATCH_INITIAL_BYTES);
    let scope = region.enter();
    let result = (|| -> Result<Option<u64>, RunError> {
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

        let (mut checker, check_diags, check_ns) = if time_check {
            let t0 = Instant::now();
            let mut checker = tsrs_checker::new_checker(prog_ref);
            let diags = checker.get_diagnostics_exported(&env.ctx, file);
            let elapsed = t0.elapsed();
            let ns = elapsed
                .as_secs()
                .checked_mul(1_000_000_000)
                .and_then(|s| s.checked_add(u64::from(elapsed.subsec_nanos())))
                .ok_or_else(|| {
                    RunError::Message("check elapsed nanoseconds overflowed u64".to_string())
                })?;
            (checker, diags, Some(ns))
        } else {
            let mut checker = tsrs_checker::new_checker(prog_ref);
            let diags = checker.get_diagnostics_exported(&env.ctx, file);
            (checker, diags, None)
        };

        let mut all_diags = file.bind_diagnostics().to_vec();
        all_diags.extend(check_diags);
        if let Some(msg) = format_semantic_diagnostics(file, all_diags).map_err(RunError::Message)? {
            drop(checker);
            return Err(RunError::Semantic(msg));
        }

        let obs_res = observe(&mut checker, file);
        drop(checker);
        obs_res.map_err(RunError::Message)?;
        Ok(check_ns)
    })();
    drop(scope);
    drop(region);
    result
}

fn dump_check(env: &SharedEnv, opts: SourceFileParseOptions, text: &'static str) -> Result<(), RunError> {
    let mut buf = String::new();
    let _ = run_one_iteration(
        env,
        opts,
        text,
        |checker, file| {
            walk_and_observe(checker, file.as_node(), env.conformance_lib, &mut |row| {
                use std::fmt::Write as _;
                let _ = writeln!(
                    buf,
                    "{} {} {} {}",
                    row.decl_kind as i16,
                    row.name_pos,
                    row.name_end,
                    row.type_tag,
                );
                Ok(())
            })
        },
        false,
    )?;
    let stdout = std::io::stdout();
    let mut out = BufWriter::new(stdout.lock());
    out.write_all(buf.as_bytes())
        .map_err(|err| format!("stdout write failed: {err}"))?;
    out.flush()
        .map_err(|err| format!("stdout write failed: {err}"))?;
    Ok(())
}

fn check_repeats(
    env: &SharedEnv,
    base_opts: SourceFileParseOptions,
    text: &'static str,
    repeats: u64,
    time_check: bool,
) -> Result<(u64, u64, Option<u64>), RunError> {
    let mut total_rows: u64 = 0;
    let mut checksum: u64 = 0;
    let mut total_check_ns: u64 = 0;

    for _ in 0..repeats {
        let check_ns = run_one_iteration(
            env,
            base_opts.clone(),
            text,
            |checker, file| {
                walk_and_observe(checker, file.as_node(), env.conformance_lib, &mut |row| {
                    total_rows = total_rows.wrapping_add(1);
                    update_checksum(&mut checksum, row);
                    Ok(())
                })
            },
            time_check,
        )?;
        if let Some(ns) = check_ns {
            total_check_ns = total_check_ns.checked_add(ns).ok_or_else(|| {
                RunError::Message("accumulated check_ns overflowed u64".to_string())
            })?;
        }
    }

    if time_check {
        if total_check_ns == 0 {
            return Err(RunError::Message(
                "check_ns measured 0; expected positive monotonic elapsed nanoseconds".to_string(),
            ));
        }
        Ok((total_rows, checksum, Some(total_check_ns)))
    } else {
        Ok((total_rows, checksum, None))
    }
}

fn run() -> Result<(), RunError> {
    let mut args = std::env::args_os().skip(1).peekable();
    let conformance_lib = args.next_if(|arg| arg == "--conformance-lib").is_some();
    let first = args.next().ok_or_else(|| USAGE.to_string())?;
    let (check_time, path) = if first == "--check-time" {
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
    if check_time && repeats == 0 {
        return Err("--check-time requires REPEATS >= 1".to_string().into());
    }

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
        conformance_lib,
        ctx: Context::default(),
    };

    if check_time {
        let (total_rows, checksum, check_ns) = check_repeats(&env, opts, text, repeats, true)?;
        println!("{total_rows} {checksum}");
        eprintln!("check_ns {}", check_ns.unwrap());
    } else if repeats == 0 {
        dump_check(&env, opts, text)?;
    } else {
        let (total_rows, checksum, _) = check_repeats(&env, opts, text, repeats, false)?;
        println!("{total_rows} {checksum}");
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
            eprintln!("tsrs-check: {msg}");
            ExitCode::FAILURE
        }
    }
}
