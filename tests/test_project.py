#!/usr/bin/env python3
"""Exercise the native project entry point against independent TypeScript."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


FLAGS = ["--noEmit", "--incremental", "false", "--pretty", "false"]
DIAGNOSTIC = re.compile(r"^(.+\(\d+,\d+\): error TS\d+)(?:$|:)", re.MULTILINE)
GLOBALS = """\
interface Array<T> {}
interface Boolean {}
interface CallableFunction {}
interface Function {}
interface IArguments {}
interface NewableFunction {}
interface Number {}
interface Object {}
interface RegExp {}
interface String {}
"""


def run(compiler, cwd, *args, libs=None):
    env = os.environ.copy()
    if libs is not None:
        env["TSRT_LIB_DIR"] = str(libs)
    return subprocess.run(
        [compiler, *args], cwd=cwd, stdin=subprocess.DEVNULL,
        text=True, capture_output=True, timeout=30, env=env,
    )


def compare(native, oracle, status):
    assert native.returncode == oracle.returncode == status, (native, oracle)
    assert native.stderr == oracle.stderr == "", (native, oracle)
    assert DIAGNOSTIC.findall(native.stdout) == DIAGNOSTIC.findall(oracle.stdout), (native, oracle)


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode())


def check_array_key_mapping(compiler, oracles, directory):
    libraries = directory / "libraries"
    put(libraries / "lib.es5.d.ts", GLOBALS + """\
declare const iterate: unique symbol;
declare const flags: unique symbol;
interface SymbolConstructor { readonly iterator: unique symbol; }
declare const Symbol: SymbolConstructor;
interface Iterable<T> { [Symbol.iterator](): { next(): { value: T; done: boolean; }; }; }

interface Array<T> {
    length: number;
    [index: number]: T;
    [iterate](): T;
}
interface Array<T> {
    readonly [flags]: { [K in keyof any[]]?: boolean };
    fix(value: T): T;
}
interface ReadonlyArray<T> {
    readonly length: number;
    readonly [index: number]: T;
    [iterate](): T;
}
interface ReadonlyArray<T> {
    [Symbol.iterator](): { next(): { value: T; done: boolean; }; };
    readonly [flags]: { [K in keyof readonly any[]]?: boolean };
}

""")
    native_options = {"strict": True, "target": "es2026", "lib": ["es5"], "types": []}
    oracle_options = {"strict": True, "target": "es2026", "noLib": True, "types": []}
    put(directory / "native.json", json.dumps({
        "compilerOptions": native_options, "files": ["main.ts"],
    }))
    put(directory / "reference.json", json.dumps({
        "compilerOptions": oracle_options, "files": ["libraries/lib.es5.d.ts", "main.ts"],
    }))
    for source, status in (
        ("""\
declare const first: ReadonlyArray<string>;
const second: ReadonlyArray<string> = ["get", "set"];
const both: ReadonlyArray<string> = [...first, ...second];
const wrong: ReadonlyArray<number> = [...first, ...second];
const badIndex: number = both[1];
interface Nodes<T> extends ReadonlyArray<T> { start: number; }
declare const nodes: Nodes<{ name: string }>;
for (const node of nodes) { const invalid: number = node.name; }
const copy: { name: string }[] = [...nodes];
const badCopy: number[] = [...nodes];
""", 2),
        ("""\
declare const array: number[];
declare const readArray: readonly number[];
const found: number = array[iterate]();
const foundReadonly: number = readArray[iterate]();
const access = array[flags];
const read = readArray[flags];
const mappedLength: boolean | undefined = access.length;
const fix: boolean | undefined = access.fix;
const numeric: boolean | undefined = access[0];
const symbol: boolean | undefined = access[iterate];
const mappedSelf: boolean | undefined = access[flags];
const readonlyNumeric: boolean | undefined = read[0];
const readonlyLength: boolean | undefined = read.length;
const readonlyNamedMethod: boolean | undefined = read[iterate];

access.length = true;
access[0] = true;
access[iterate] = true;
read[iterate] = true;

type WriteFlags = { -readonly [K in keyof readonly any[]]-?: boolean };
declare const writable: WriteFlags;
const required: boolean = writable.length;
const indexRequired: boolean = writable[3];
writable.length = false;
writable[0] = false;
""", 0),
        ("""\
declare const unrelated: unique symbol;
declare const array: number[];
declare const readArray: readonly number[];
const active = array[flags];
const read = readArray[flags];
const required: boolean = active.length;
active.length = "bad";
active[2] = 2;
active[iterate] = 3;
active.unknownName;
active[unrelated];
array[flags] = {};
read.length = false;
read[3] = true;

type FixedFlags = { readonly [K in keyof any[]]+?: boolean };
declare const fixed: FixedFlags;
fixed.length = false;
fixed[3] = true;
fixed[iterate] = true;
""", 2),
    ):
        put(directory / "main.ts", source)
        native = run(compiler, directory, "-p", "native.json", *FLAGS, libs=libraries)
        for oracle in oracles:
            compare(native, run(oracle, directory, "-p", "reference.json", *FLAGS), status)

    put(directory / "main.ts", """\
interface Custom extends Iterable<string>, ReadonlyArray<number> {}
declare const values: Custom;
for (const item of values) { const n: number = item; }
""")
    custom = run(compiler, directory, "-p", "native.json", *FLAGS, libs=libraries)
    assert custom.returncode == 1 and "custom iterable protocol" in custom.stderr, custom


def check_declaration_policy(compiler, oracles, directory):
    put(directory / "tsconfig.json", '{"compilerOptions":{"noLib":true,"skipLibCheck":true},"files":["globals.d.ts","src/main.ts"]}')
    put(directory / "globals.d.ts", GLOBALS)
    declarations = directory / "types" / "inputs.d.ts"
    put(declarations, """\
type UnusedDeclaration = MissingDeclarationType;
type ProjectNumber = number;
declare const ambientCount: ProjectNumber;
declare function ambientDouble(n: ProjectNumber): ProjectNumber;
""")
    source = directory / "src" / "main.ts"
    prefix = '/// <reference path="../types/inputs.d.ts" />\n'
    put(source, prefix + "const valid: ProjectNumber = ambientDouble(ambientCount);\n")

    def check(flags, status):
        native = run(compiler, source.parent, "-p", "..", *FLAGS, *flags)
        for oracle in oracles:
            expected = run(oracle, source.parent, "-p", "..", *FLAGS, *flags)
            compare(native, expected, status)
        return native.stdout

    assert check([], 0) == ""
    expected_declaration = "../types/inputs.d.ts(1,26): error TS2304: Cannot find name 'MissingDeclarationType'."
    assert check(["--skipLibCheck", "false"], 2).splitlines() == [expected_declaration]
    put(source, prefix + 'const invalid: string = ambientDouble(ambientCount);\nambientCount = 1;\n')
    expected_source = [
        "main.ts(2,7): error TS2322",
        "main.ts(3,1): error TS2588: Cannot assign to 'ambientCount' because it is a constant.",
    ]
    assert check(["--skipLibCheck", "true"], 2).splitlines() == expected_source
    all_diagnostics = [*expected_source, expected_declaration]
    assert check(["--skipLibCheck", "false"], 2).splitlines() == all_diagnostics
    assert check(["--skipLibCheck", "false", "--skipDefaultLibCheck"], 2).splitlines() == all_diagnostics
    listing = run(compiler, source.parent, "-p", "..", *FLAGS, "--skipLibCheck", "--listFilesOnly")
    assert listing.returncode == 0 and str(declarations) in listing.stdout, listing

    put(declarations, """\
declare namespace AmbientShapes {
    export type Broken = MissingDeclarationType;
    export interface Options { size: number }
}
""")
    put(source, prefix + "const options: AmbientShapes.Options = { size: 1 };\n")
    assert check([], 0) == ""
    expected_declaration = "../types/inputs.d.ts(2,26): error TS2304: Cannot find name 'MissingDeclarationType'."
    assert check(["--skipLibCheck", "false"], 2).splitlines() == [expected_declaration]
    put(source, prefix + 'const options: AmbientShapes.Options = { size: "large" };\n')
    assert check([], 2).splitlines() == ["main.ts(2,42): error TS2322"]

    put(declarations, "interface Unfinished {\n")
    syntax = run(compiler, source.parent, "-p", "..", *FLAGS)
    assert syntax.returncode == 1 and syntax.stdout == "" and "inputs.d.ts(2,1) unsupported" in syntax.stderr, syntax

    put(declarations, "declare function eval(arguments: string): number;\n")
    calls = "".join(f'const value{index}: number = eval("value");\n' for index in range(32))
    put(source, prefix + calls + 'const finalValue: number = eval("last");\n')
    assert check([], 0) == check(["--skipLibCheck", "false"], 0) == ""
    put(source, prefix + calls + 'const finalValue: number = eval(1);\n')
    expected_argument = ["main.ts(34,33): error TS2345"]
    assert DIAGNOSTIC.findall(check([], 2)) == expected_argument
    assert DIAGNOSTIC.findall(check(["--skipLibCheck", "false"], 2)) == expected_argument

    put(declarations, "declare var arguments: number;\n")
    put(source, prefix + "const valid: number = arguments;\n")
    assert check([], 0) == ""
    expected_name = "../types/inputs.d.ts(1,13): error TS1100: Invalid use of 'arguments' in strict mode."
    assert check(["--skipLibCheck", "false"], 2).splitlines() == [expected_name]

    put(source, prefix + 'let eval: number = arguments;\n'
        'class Holder { read(arguments: number): number { return arguments; } }\n')
    expected_source = [
        "main.ts(2,5): error TS1100: Invalid use of 'eval' in strict mode.",
        "main.ts(3,21): error TS1210: Invalid use of 'arguments'. Class definitions are automatically in strict mode.",
    ]
    assert check([], 2).splitlines() == expected_source
    assert check(["--skipLibCheck", "false"], 2).splitlines() == [*expected_source, expected_name]

    put(declarations, "declare const shared: number;\ndeclare const shared: string;\n")
    put(source, prefix + "const valid: number = shared;\n")
    assert check([], 0) == ""
    expected_conflicts = [
        "../types/inputs.d.ts(1,15): error TS2451: Cannot redeclare block-scoped variable 'shared'.",
        "../types/inputs.d.ts(2,15): error TS2451: Cannot redeclare block-scoped variable 'shared'.",
    ]
    assert check(["--skipLibCheck", "false"], 2).splitlines() == expected_conflicts

    put(declarations, "declare const shared: number;\n")
    put(source, prefix + 'const shared: string = "source";\nconst invalid: string = shared;\n')
    expected_visible = [
        "main.ts(2,7): error TS2451: Cannot redeclare block-scoped variable 'shared'.",
        "main.ts(3,7): error TS2322",
    ]
    assert check([], 2).splitlines() == expected_visible
    assert check(["--skipLibCheck", "false"], 2).splitlines() == [*expected_visible, expected_conflicts[0]]

    put(declarations, "interface CombinedValue { label: number; left: number; }\n")
    put(source, prefix + 'interface CombinedValue { label: string; right: string; }\n'
        'const invalid: CombinedValue = { label: "x", left: 1, right: "y" };\n')
    expected_merge = ["main.ts(2,27): error TS2717", "main.ts(3,34): error TS2322"]
    assert DIAGNOSTIC.findall(check([], 2)) == expected_merge
    assert DIAGNOSTIC.findall(check(["--skipLibCheck", "false"], 2)) == expected_merge


def check_conditional_infer_usage(compiler, oracles, directory):
    put(directory / "globals.d.ts", GLOBALS)
    put(directory / "tsconfig.json", json.dumps({
        "compilerOptions": {"noLib": True, "noUnusedParameters": True},
        "files": ["globals.d.ts", "source.ts"],
    }))
    put(directory / "source.ts", """\
type Shadow<T, U> = T extends { value: infer U } ? U : 0;
type Unused<T> = T extends { value: infer R } ? 1 : 0;
type Kept<T, U> = T extends { value: infer R } ? R : U;
type Ignored<T> = T extends { value: infer _R } ? 1 : 0;
const shadow: Shadow<string, number> = 0;
const unused: Unused<string> = 0;
const kept: Kept<string, number> = 0;
const ignored: Ignored<string> = 0;
""")
    native = run(compiler, directory, "-p", ".", *FLAGS)
    for oracle in oracles:
        compare(native, run(oracle, directory, "-p", ".", *FLAGS), 2)
    assert DIAGNOSTIC.findall(native.stdout) == [
        "source.ts(1,16): error TS6196",
        "source.ts(2,43): error TS6196",
    ]


def check_strictness_overrides(compiler, oracles, directory):
    libraries = directory / "libraries"
    put(libraries / "lib.es5.d.ts", GLOBALS)
    put(directory / "base.json", json.dumps({
        "compilerOptions": {"strict": True, "target": "es2026", "lib": ["es5"], "types": []},
        "files": ["source.ts"],
    }))
    put(directory / "loose.json", json.dumps({
        "extends": "./base",
        "compilerOptions": {"strictNullChecks": False, "strictFunctionTypes": False},
    }))
    put(directory / "nulls.json", '{"extends":"./loose","compilerOptions":{"strictNullChecks":true}}')
    put(directory / "variance.json", '{"extends":"./loose","compilerOptions":{"strictFunctionTypes":true}}')
    put(directory / "strict-alias.json", json.dumps({
        "extends": "./base",
        "compilerOptions": {"strict": False, "noImplicitAny": True, "noImplicitThis": True, "alwaysStrict": True},
    }))

    def check(profile, status):
        native = run(compiler, directory, "-p", profile, *FLAGS, libs=libraries)
        for oracle in oracles:
            compare(native, run(oracle, directory, "-p", profile, *FLAGS), status)
        return native.stdout

    source = directory / "source.ts"
    # Distinct object types take the walk beyond the former 512-type limit.
    fields = "".join(f"  f{i}: {{ id: number }};\n" for i in range(513))
    put(source, "interface Tree { root?: Tree;\n" + fields + "}\n"
                "declare function choose<T extends Tree>(): T;\n"
                "const result = choose();\n"
                "const good: number = result.f0.id;\n"
                "const bad: string = result.f512.id;\n")
    assert DIAGNOSTIC.findall(check("base.json", 2)) == ["source.ts(519,7): error TS2322"]

    # The walk visits the first field last. Its type parameter is still pending.
    put(source, "interface Pending<T> { first: T;\n" + fields + "}\n"
                "declare function choose<T extends Pending<T>>(): T;\n"
                "const result = choose();\n")
    pending = run(compiler, directory, "-p", "base.json", *FLAGS, libs=libraries)
    assert pending.returncode == 1 and "unresolved type parameter in inference constraint" in pending.stderr, pending

    # Raw template CRLF cooks to LF. An escaped CR stays separate from a following LF.
    put(source, 'const one: "a\\nb" = `a\r\nb`;\n'
                'const two: "a\\nb" = `a\r\n${"b"}`;\n'
                'const three: "a\\r\\nb" = `a\\r${"\\n"}b`;\n')
    check("base.json", 0)

    put(source, """\
declare const source: {value?: number} | null;
const value: number = source.value;
declare const lookup: "value" | null;
const keyed: number = source[lookup];
let unassigned: number;
const read: number = unassigned;
const earlier: number = later;
let later: number;
declare function accepts(value: number): number;
const fromCall: number = accepts(undefined);
function maybeReturns(value?: number): number {
    if (value) { return null; }
}
class PendingValue { contents: number; }
namespace OptionScope {
    export function use(value: number): number { return value; }
}
const callback = () => OptionScope.use(null);
""")
    expected_loose = ["source.ts(7,25): error TS2448"]
    assert DIAGNOSTIC.findall(check("loose.json", 2)) == expected_loose
    assert DIAGNOSTIC.findall(check("strict-alias.json", 2)) == expected_loose
    assert DIAGNOSTIC.findall(check("variance.json", 2)) == expected_loose
    assert check("nulls.json", 2) == check("base.json", 2)

    put(source, """\
const implicit = null;
let evolving = undefined;
evolving = 3;
const invalid: string = evolving;
function inferred() { return null; }
const inferredObject = { value: null };
declare const bare: null;
bare();
const badIndex = [1, 2][undefined];
const badAssign: never = null;
const stillMissing: { value: number } = {};
null();
""")
    errors = check("loose.json", 2)
    assert DIAGNOSTIC.findall(errors) == [
        "source.ts(1,7): error TS7005",
        "source.ts(4,7): error TS2322",
        "source.ts(5,10): error TS7010",
        "source.ts(6,26): error TS7018",
        "source.ts(8,1): error TS2721",
        "source.ts(9,25): error TS2538",
        "source.ts(10,7): error TS2322",
        "source.ts(11,7): error TS2741",
        "source.ts(12,1): error TS2721",
    ]

    put(source, """\
interface AnimalValue { label: string; }
interface DogValue extends AnimalValue { breed: string; }
interface FishValue extends AnimalValue { fins: number; }
declare const forDog: (value: DogValue) => string;
declare const forAnimal: (value: AnimalValue) => string;
const direct: (value: AnimalValue) => string = forDog;
const stillDisjoint: (value: FishValue) => string = forDog;
const method: {handle(value: AnimalValue): string} = {handle: forDog};
const property: {handle: (value: AnimalValue) => string} = {handle: forDog};
declare function consume(callback: (value: AnimalValue) => string): string;
const fromCall: string = consume(forDog);
function factory(): (value: AnimalValue) => string { return forDog; }
declare const takesAnimalCallback: (callback: (value: AnimalValue) => string) => string;
const unsafeHigherOrder: (callback: (value: DogValue) => string) => string = takesAnimalCallback;
const wrongReturn: (value: AnimalValue) => number = forAnimal;
""")
    expected_loose = [
        "source.ts(7,7): error TS2322",
        "source.ts(14,7): error TS2322",
        "source.ts(15,7): error TS2322",
    ]
    assert DIAGNOSTIC.findall(check("loose.json", 2)) == expected_loose
    assert DIAGNOSTIC.findall(check("strict-alias.json", 2)) == expected_loose
    assert DIAGNOSTIC.findall(check("nulls.json", 2)) == expected_loose
    assert check("variance.json", 2) == check("base.json", 2)

    put(directory / "unused.json", '{"extends":"./loose","compilerOptions":{"noUnusedParameters":true}}')
    assert check("unused.json", 2) == check("loose.json", 2)
    put(directory / "re-enabled.json", json.dumps({
        "extends": "./unused",
        "compilerOptions": {
            "strict": False, "noImplicitAny": True, "noImplicitThis": True, "alwaysStrict": True,
            "strictNullChecks": True, "strictFunctionTypes": True, "noUnusedParameters": False,
        },
    }))
    assert check("re-enabled.json", 2) == check("base.json", 2)

    put(source, """\
declare const host: { open(name: string): number; close(fd: number): void; ready?(): void };
const openFile = host.open && ((name: string) => host.open(name));
function save(name: string) {
    let fd: number;
    try { fd = openFile(name); }
    finally { if (fd !== undefined) host.close(fd); }
    const bad: string = fd;
}
declare function enabled(): boolean;
if (host.ready && enabled()) host.ready();
const flag: number = host.ready && enabled();
""")
    assert DIAGNOSTIC.findall(check("loose.json", 2)) == [
        "source.ts(7,11): error TS2322", "source.ts(11,7): error TS2322",
    ]

    put(source, """\
interface Settings { id: number }
declare function load(): Settings;
namespace App { export let settings: Settings; }
function restore() {
    try { App.settings = load(); }
    catch { App.settings = "bad"; }
    finally { const bad: string = App.settings.id; }
}
""")
    assert DIAGNOSTIC.findall(check("loose.json", 2)) == [
        "source.ts(6,13): error TS2322", "source.ts(7,21): error TS2322",
    ]
    strict = run(compiler, directory, "-p", "base.json", *FLAGS, libs=libraries)
    assert strict.returncode == 1 and "outer assignment across an exception boundary" in strict.stderr, strict

    put(source, """\
declare function stamp(): number;
declare function on(): boolean;
declare const key: string;
interface Match { index: number; }
declare function match(key: string): Match;
const size: number = key && stamp();
const ready: boolean = key && on();
const pattern: Match = key && match(key);
const measure: number = key && stamp() || stamp();
const wrong: string = key && stamp();
declare const data: number[];
const block: boolean = data || on() || on();
const wrongArray: number[] = data || on();
function compare<T>(cmp: (a: T, b: T) => number, eq?: (a: T, b: T) => boolean) {
    const combined = eq || cmp;
    const bad: (a: T, b: T) => number = combined;
}
declare const guard: string | boolean;
const guarded: Match = guard && match(key);
declare const entry: Match | 1;
const missingZero: Match | 1 = on() && entry;
const withZero: Match | 1 | 0 = on() && entry;
enum Choice { None, Some }
declare const choice: Match | Choice.Some;
const missingNone: Match | Choice.Some = on() && choice;
const withNone: Match | Choice = on() && choice;
const visible = pattern && pattern.index && stamp() !== 0 && stamp() > 0;
const withIndex: 0 | boolean = visible;
const withoutIndex: boolean = visible;
if (visible === 0) { const only: 0 = visible; }
""")
    assert DIAGNOSTIC.findall(check("base.json", 2)) == [
        "source.ts(6,7): error TS2322", "source.ts(7,7): error TS2322", "source.ts(8,7): error TS2322",
        "source.ts(10,7): error TS2322", "source.ts(12,7): error TS2322", "source.ts(16,11): error TS2322",
        "source.ts(19,7): error TS2322", "source.ts(21,7): error TS2322", "source.ts(22,7): error TS2322",
        "source.ts(25,7): error TS2322", "source.ts(26,7): error TS2322", "source.ts(29,7): error TS2322",
    ]
    assert DIAGNOSTIC.findall(check("loose.json", 2)) == [
        "source.ts(10,7): error TS2322", "source.ts(12,7): error TS2322",
        "source.ts(13,7): error TS2322", "source.ts(16,11): error TS2322",
        "source.ts(21,7): error TS2322", "source.ts(25,7): error TS2322", "source.ts(30,5): error TS2367",
    ]

    # A closed recursive interface need not be traversed to infer the callback return type.
    fields = "".join(f"field{i}: {{ value: number }}; " for i in range(260))
    put(source, "interface Branch { next: Branch; " + fields + "}\n" + """\
declare const branch: Branch;
declare function mapNode<T, U>(value: T, f: (node: T) => U): U;
const n = mapNode(branch, x => x.next.field259.value);
const wrong: string = n;
const missing = mapNode(branch, x => x.missing);
""")
    for profile in ("base.json", "loose.json"):
        assert DIAGNOSTIC.findall(check(profile, 2)) == [
            "source.ts(5,7): error TS2322", "source.ts(6,40): error TS2339",
        ]

    put(libraries / "lib.es5.d.ts", GLOBALS + """\
interface ReadonlyArray<T> {
    readonly length: number;
    readonly [index: number]: T;
    each(visit: (item: T) => void): void;
}
""")
    put(source, """\
declare function isList(x: any): x is ReadonlyArray<{}>;
function flatten<T>(value: T | ReadonlyArray<T>) {
    if (isList(value)) {
        const list: ReadonlyArray<T> = value;
        const wrong: number = list[0];
    } else {
        const element: T = value;
        const wrong: string = element;
    }
}
function bounds<T, U extends T, V extends void>(t: T, u: U, v: V) {
    const a: {} = t;
    const b: {} = u;
    const c: {} = v;
}
""")
    assert DIAGNOSTIC.findall(check("loose.json", 2)) == [
        "source.ts(5,15): error TS2322", "source.ts(8,15): error TS2322",
        "source.ts(14,11): error TS2322",
    ]

    put(source, """\
declare function find<T, S extends T>(array: ReadonlyArray<T>, f: (item: T) => item is S): S | undefined;
declare function find<T>(array: ReadonlyArray<T>, f: (item: T) => boolean): T | undefined;
declare const items: ReadonlyArray<number>;
const first: 1 | undefined = find(items, x => x === 1);
const value: number = find(items, x => x > 0);
const wrong: string = find(items, x => x > 0);
const bad = find(items, x => x + 1);
declare const small: ReadonlyArray<1 | 2>;
const exact: 1 | 2 | undefined = find(small, (x: number) => true);
const guard: string | undefined = find(items, (x: unknown) => typeof x === "string");
""")
    failures = ["source.ts(6,7): error TS2322", "source.ts(7,30): error TS2769"]
    assert DIAGNOSTIC.findall(check("loose.json", 2)) == [*failures, "source.ts(9,7): error TS2322"]
    assert DIAGNOSTIC.findall(check("base.json", 2)) == ["source.ts(5,7): error TS2322", *failures]

    put(source, """\
interface Leaf { kind: "leaf"; text: string; }
interface Branch { kind: "branch"; children: Tree[]; }
type Tree = Leaf | Branch;
interface Nodes<T> extends ReadonlyArray<T> { start: number; }
declare function filter<T, S extends T>(array: T[], test: (item: T) => item is S): S[];
declare function filter<T>(array: T[], test: (item: T) => boolean): T[];
declare function filter<T, S extends T>(array: ReadonlyArray<T>, test: (item: T) => item is S): ReadonlyArray<S>;
declare function filter<T>(array: ReadonlyArray<T>, test: (item: T) => boolean): ReadonlyArray<T>;
declare const nodes: Nodes<Tree>;
const leaves = filter(nodes, (t): t is Leaf => t.kind === "leaf");
const valid: string = leaves[0].text;
const invalid: number = leaves[0].text;
leaves[0] = leaves[1];
const items = filter(nodes, t => t.kind === "branch");
const kids: Tree[] = items[0].children;
const bad = items[0].text;
const wrong = filter(nodes, t => t.bad);
declare const leaf: Leaf;
declare const readonlyLeaves: ReadonlyArray<Leaf>;
const list = leaf.text === "" ? readonlyLeaves : [leaf];
const filtered = filter(list, item => item.text !== "");
filtered[0] = leaf;
const other = leaf.text === "" ? [leaf] : readonlyLeaves;
other[0] = leaf;
const mutable: Leaf[] = leaf.text === "" ? readonlyLeaves : [leaf];
""")
    for profile in ("base.json", "loose.json"):
        assert DIAGNOSTIC.findall(check(profile, 2)) == [
            "source.ts(12,7): error TS2322", "source.ts(13,1): error TS2542",
            "source.ts(16,22): error TS2339", "source.ts(17,36): error TS2339",
            "source.ts(22,1): error TS2542", "source.ts(24,1): error TS2542",
            "source.ts(25,7): error TS4104",
        ]

    put(source, """\
interface Entry { name: string; }
interface Grid { rows?: ReadonlyArray<number>; }
declare function load(): ReadonlyArray<number>;
declare function fail(marker: Function): never;
function check(marker?: Function): void { fail(marker || check); }
function rows(grid: Grid): ReadonlyArray<number> {
    grid.rows || (grid.rows = load());
    return grid.rows;
}
declare const entry: Entry;
declare const foreign: { count: number };
const first: Entry = entry || foreign;
const bad: string = rows({})[0];
function select<T>(ready: boolean, value: T) {
    const required: T = ready && value;
    return required;
}
declare const grid: Grid;
declare const values: number[];
const list = grid.rows || values;
const mutable: number[] = list;
const firstRow: number = (grid.rows || [])[0];
const readonlyRows: ReadonlyArray<number> = grid.rows || [];
const strings: ReadonlyArray<string> = values;
""")
    failures = ["source.ts(13,7): error TS2322"]
    arrays = ["source.ts(21,7): error TS4104", "source.ts(24,7): error TS2322"]
    assert DIAGNOSTIC.findall(check("loose.json", 2)) == ["source.ts(12,7): error TS2322", *failures, *arrays]
    assert DIAGNOSTIC.findall(check("base.json", 2)) == [*failures, "source.ts(15,11): error TS2322", *arrays]


def check_unused_options(compiler, oracles, directory):
    put(directory / "base.json", '{"compilerOptions":{"noLib":true,"strict":true,'
        '"skipLibCheck":true,"types":[]},"files":["globals.d.ts","first.ts","second.ts"]}')
    put(directory / "globals.d.ts", GLOBALS + "interface Library<T, U> { value: T; }\n")
    put(directory / "first.ts", """\
namespace Work {
    export const visible = 1;
    const hidden = 2;
    type HiddenType = number;
    export function check(_ignored: number, unused: number, used: number): number {
        let writtenOnly = 0;
        writtenOnly = 1;
        const captured = used;
        const read = (): number => captured;
        return read();
    }
}
""")
    put(directory / "second.ts", """\
namespace Work {
    export const fromFirst = visible;
}
""")
    for locals_enabled, parameters_enabled, count in [
        (False, False, 0), (True, False, 3), (False, True, 1), (True, True, 4),
    ]:
        local_policy = str(locals_enabled).lower()
        parameter_policy = str(parameters_enabled).lower()
        put(directory / "tsconfig.json", '{"extends":"./base.json","compilerOptions":'
            f'{{"noUnusedLocals":{local_policy},"noUnusedParameters":{parameter_policy}}}}}')
        native = run(compiler, directory, "-p", ".", *FLAGS)
        for oracle in oracles:
            expected = run(oracle, directory, "-p", ".", *FLAGS)
            compare(native, expected, 2 if count else 0)
            assert native.stdout == expected.stdout, (native, expected)
        assert len(native.stdout.splitlines()) == count, native

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--tsc", type=Path, default=Path(__file__).parent / "node_modules/.bin/tsc")
    parser.add_argument("--tsrs", type=Path)
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    # Keep an installed tsc launcher path intact when it is a package-manager shim.
    tsc = args.tsc.absolute()
    oracle_version = run(tsc, Path.cwd(), "--version")
    assert oracle_version.stdout.strip() == "Version 7.1.2", oracle_version
    oracles = [tsc]
    if args.tsrs:
        tsrs = args.tsrs.resolve()
        version = run(tsrs, Path.cwd(), "--version")
        assert version.stdout.strip() == "Version 7.1.2 (tsrs 7.1.0, microsoft/TypeScript@715a8bf8d11b)", version
        oracles.append(tsrs)

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        project = root / "pkg"
        put(root / "config/base.json", """\
{
  // Resolve both roots and excludes from the config that defines them.
  "files": ["../common/globals.d.ts"],
  "include": ["../pkg/sourc?/**/*.ts"],
  "exclude": ["../pkg/source/ignored", "../pkg/**/*.skip.ts"],
  "compilerOptions": {
    "noLib": true, "types": [], "declaration": true, "sourceMap": true,
    "incremental": true, "noEmit": false, "pretty": true, "outDir": "../out",
  },
}
""")
        put(project / "tsconfig.json", '{"extends":"../config/base","exclude":["source/**/ignored/**","**/*.skip.ts"]}')
        put(root / "common/globals.d.ts", GLOBALS)
        put(project / "deps/number.ts", "const total: number = 42")
        first = project / "source/a.ts"
        second = project / "source/nested/z.ts"
        # Separate parsing preserves the first file's EOF before a leading '('.
        put(first, '/// <reference preserve="true" path="../deps/number.ts" />\n(total);\n')
        put(project / "source/zz.ts", "const nestedInput: string = 'valid';\n")
        # A directly included file is processed before children of its directory.
        put(second, "const label: string = nestedInput;\n")
        put(project / "source/a.d.ts", "this shadowed declaration must not be loaded !")
        put(project / "source/ignored/fail.ts", "this is not TypeScript !")
        put(project / "source/nested/filtered.skip.ts", "this is not TypeScript !")
        put(project / "source/nested/ignored.js", "this is not JS !")
        before = {path.relative_to(root) for path in root.rglob("*")}
        native = run(compiler, root, "--noEmit", "--project", "pkg", "--pretty", "false", "--incremental", "false")
        oracle = run(tsc, root, "-p", "pkg", *FLAGS)
        compare(native, oracle, 0)
        assert not native.stdout

        listing = run(compiler, root, "-p", "pkg/tsconfig.json", *FLAGS, "--listFilesOnly")
        oracle_listing = run(tsc, root, "-p", "pkg/tsconfig.json", *FLAGS, "--listFilesOnly")
        assert listing.returncode == oracle_listing.returncode == 0, (listing, oracle_listing)
        assert listing.stdout == oracle_listing.stdout, (listing, oracle_listing)
        assert len(listing.stdout.splitlines()) == 5

        put(first, '/// <reference path="../deps/number.ts" />\r\n/*😀*/ const first: string = total;\r\n')
        put(second, 'const second: boolean = nestedInput;\n')
        native = run(compiler, root, "-p", "pkg", *FLAGS)
        oracle = run(tsc, root, "-p", "pkg", *FLAGS)
        compare(native, oracle, 2)
        assert native.stdout.splitlines() == [
            "pkg/source/a.ts(2,14): error TS2322",
            "pkg/source/nested/z.ts(1,7): error TS2322",
        ], native
        outside = run(compiler, project / "deps", "-p", "..", *FLAGS)
        outside_oracle = run(tsc, project / "deps", "-p", "..", *FLAGS)
        compare(outside, outside_oracle, 2)
        assert {path.relative_to(root) for path in root.rglob("*")} == before

        put(first, '/// <reference path="../deps/number.ts" />\nconst first = absentCrossFileName;\n')
        put(second, 'total = 17;\nfunction show(input) { return input; }\n')
        native = run(compiler, root, "-p", "pkg", *FLAGS)
        oracle = run(tsc, root, "-p", "pkg", *FLAGS)
        compare(native, oracle, 2)
        assert native.stdout == oracle.stdout and len(native.stdout.splitlines()) == 3, (native, oracle)

        missing = run(compiler, root, "-p", "pkg", "--noEmit", "--pretty", "false", "--incremental", "true")
        assert missing.returncode == 1 and "requires --incremental false" in missing.stderr, missing
        put(first, '/// <reference path="../deps/missing.ts" />\nconst first = 1;\n')
        missing = run(compiler, root, "-p", "pkg", *FLAGS)
        assert missing.returncode == 1 and missing.stdout == "" and "missing.ts" in missing.stderr, missing

        put(first, '/// <reference types="node" />\nconst first = 1;\n')
        unsupported = run(compiler, root, "-p", "pkg", *FLAGS)
        assert unsupported.returncode == 1 and "triple-slash reference attribute" in unsupported.stderr, unsupported
        put(first, "export const external = 1;\n")
        external = run(compiler, root, "-p", "pkg", *FLAGS)
        assert external.returncode == 1 and external.stdout == "" and "a.ts(1,1)" in external.stderr, external

        put(project / "tsconfig.json", '{"extends":"../config/base","compilerOptions":{"strictNullChecks":false}}')
        put(first, '/// <reference path="../deps/number.ts" />\nconst first: number = null;\n')
        put(second, 'const second: number = undefined;\n')
        native = run(compiler, root, "-p", "pkg", *FLAGS)
        for oracle in oracles:
            compare(native, run(oracle, root, "-p", "pkg", *FLAGS), 0)

        put(project / "tsconfig.json", '{"extends":"../config/base","exclude":["source/ignored","**/*.skip.ts"]}')
        put(first, 'const explicitKey: PropertyKey = "key";\n')
        unsupported = run(compiler, root, "-p", "pkg", *FLAGS)
        assert unsupported.returncode == 1 and "PropertyKey without a project declaration" in unsupported.stderr, unsupported

        put(project / "tsconfig.json", '{"compilerOptions":{"noLib":true},"files":["source/a.ts"]}')
        put(first, "const first = 1;\n")
        missing_globals = run(compiler, root, "-p", "pkg", *FLAGS)
        oracle_globals = run(tsc, root, "-p", "pkg", *FLAGS)
        assert missing_globals.returncode == oracle_globals.returncode == 2, (missing_globals, oracle_globals)
        assert missing_globals.stdout == oracle_globals.stdout, (missing_globals, oracle_globals)

        libraries = root / "libraries"
        bundled = libraries / "lib.es2015.d.ts"
        component = libraries / "lib.es2015.core.d.ts"
        put(bundled, '/// <reference lib="es2015.core" preserve="true" />\n' + GLOBALS)
        put(component, 'declare const libraryValue: number;\n')
        put(project / "tsconfig.json", '{"compilerOptions":{"target":"ES2017","lib":["ES2015"]},"files":["source/a.ts"]}')
        put(project / "oracle.json", '{"compilerOptions":{"noLib":true},"files":["../libraries/lib.es2015.d.ts","../libraries/lib.es2015.core.d.ts","source/a.ts"]}')
        put(first, "const fromLibrary: number = libraryValue;\n")
        native = run(compiler, project, "-p", ".", *FLAGS, libs=libraries)
        oracle = run(tsc, project, "-p", "oracle.json", *FLAGS)
        compare(native, oracle, 0)
        put(component, 'declare const libraryValue: AbsentLibraryType;\n')
        native = run(compiler, project, "-p", ".", *FLAGS, libs=libraries)
        oracle = run(tsc, project, "-p", "oracle.json", *FLAGS)
        compare(native, oracle, 2)
        assert native.stdout == oracle.stdout, (native, oracle)
        put(project / "tsconfig.json", '{"compilerOptions":{"target":"ES2017","lib":["ES2015"],"skipLibCheck":true},"files":["source/a.ts"]}')
        skipped = run(compiler, project, "-p", ".", *FLAGS, libs=libraries)
        assert skipped.returncode == 1 and skipped.stdout == "" and "cannot defer" in skipped.stderr, skipped
        put(component, 'type UnusedLibraryAlias = AbsentLibraryType;\ndeclare const libraryValue: number;\n')
        native = run(compiler, project, "-p", ".", *FLAGS, "--skipLibCheck", "false", libs=libraries)
        oracle = run(tsc, project, "-p", "oracle.json", *FLAGS)
        compare(native, oracle, 2)
        assert native.stdout == oracle.stdout, (native, oracle)
        skipped = run(compiler, project, "-p", ".", *FLAGS, "--skipLibCheck", "false", "--skipDefaultLibCheck", libs=libraries)
        assert skipped.returncode == 0 and skipped.stdout == skipped.stderr == "", skipped

        check_array_key_mapping(compiler, oracles, root / "array-mapping")
        check_declaration_policy(compiler, oracles, root / "declaration-policy")
        check_conditional_infer_usage(compiler, oracles, root / "conditional-infer-usage")
        check_strictness_overrides(compiler, oracles, root / "strictness-overrides")
        check_unused_options(compiler, oracles, root / "unused-options")

        unicode_project = root / "unicode"
        put(unicode_project / "tsconfig.json", '{"compilerOptions":{"noLib":true},"files":["globals.d.ts"],"include":["?.ts"]}')
        put(unicode_project / "globals.d.ts", GLOBALS)
        put(unicode_project / "é.ts", "const unicodePath = 1;\n")
        put(unicode_project / "ignored.ts", "this would be rejected !\n")
        listing = run(compiler, unicode_project, "-p", ".", *FLAGS, "--listFilesOnly")
        oracle_listing = run(tsc, unicode_project, "-p", ".", *FLAGS, "--listFilesOnly")
        assert listing.returncode == oracle_listing.returncode == 0, (listing, oracle_listing)
        assert listing.stdout == oracle_listing.stdout and "é.ts" in listing.stdout, (listing, oracle_listing)

    print("Project CLI passed source discovery, cross-file checks, diagnostics and no-emit cases")


if __name__ == "__main__":
    main()
