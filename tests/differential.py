"""Compare each standalone script with the pinned TypeScript compiler."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
TSC = TESTS / "node_modules/.bin/tsc"
FLAGS = [
    "--ignoreConfig", "--strict", "--target", "es2026", "--module", "esnext",
    "--moduleDetection", "legacy", "--newLine", "lf", "--pretty", "false",
    "--skipLibCheck", "--types", "",
]


def reference(source, output):
    result = subprocess.run(
        [TSC, *FLAGS, "--outDir", output, source], cwd=TESTS, capture_output=True
    )
    errors = []
    for line in result.stdout.decode().splitlines():
        if errors and line.startswith("  "):  # continuation of a diagnostic message
            continue
        match = re.fullmatch(r".+\.ts\((\d+),(\d+)\): error (TS\d+): .*", line)
        if not match:
            raise SystemExit(f"Unexpected tsc output for {source.name}: {line}")
        row, column, code = match.groups()
        errors.append(f"{row}:{column} {code}\n")

    invalid = source.name.endswith(".errors.ts")
    if result.stderr or result.returncode != (2 if invalid else 0) or bool(errors) != invalid:
        raise SystemExit(f"Unexpected reference result for {source.name}: {result}")
    js = (output / source.with_suffix(".js").name).read_bytes()
    if not js.startswith(b'"use strict";\n') or b"\r" in js or not js.endswith(b"\n"):
        raise SystemExit(f"Unexpected reference emit for {source.name}: {js!r}")
    return result.returncode, js, "".join(errors).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/rts")
    args = parser.parse_args()
    if not TSC.exists():
        parser.error("Install TypeScript with (cd tests && nub ci)")
    if subprocess.check_output([TSC, "--version"]).strip() != b"Version 7.1.2":
        parser.error("Expected TypeScript 7.1.2")
    if not args.reference_only and not args.compiler.is_file():
        parser.error("Build ./build/rts first")

    sources = sorted((TESTS / "fixtures").glob("*.ts"))
    if not sources:
        parser.error("No fixtures found")
    coverage_dir = TESTS / "coverage"
    coverage_sources = sorted(coverage_dir.glob("*.ts")) if coverage_dir.is_dir() else []
    all_sources = sources + coverage_sources
    failures = 0
    with tempfile.TemporaryDirectory() as output:
        for source in all_sources:
            expected = reference(source, Path(output))
            if args.reference_only:
                print(source.name, expected[2].decode().strip() or "OK")
                continue
            result = subprocess.run(
                [args.compiler.resolve(), source.relative_to(ROOT)], cwd=ROOT, capture_output=True
            )
            actual = result.returncode, result.stdout, result.stderr
            if actual != expected:
                failures += 1
                for field, want, got in zip(("exit", "JS", "diagnostics"), expected, actual):
                    if want != got:
                        print(f"{source.name} {field}\n  expected {want!r}\n  received {got!r}")
        if not args.reference_only:
            # Verify previously unsupported simple array syntax is now supported.
            supported = Path(output) / "supported_array.ts"
            supported.write_text("const xs = [1];\n")
            expected = reference(supported, Path(output))
            result = subprocess.run([args.compiler.resolve(), supported], capture_output=True)
            actual = result.returncode, result.stdout, result.stderr
            if actual != expected:
                failures += 1
                for field, want, got in zip(("exit", "JS", "diagnostics"), expected, actual):
                    if want != got:
                        print(f"supported_array.ts {field}\n  expected {want!r}\n  received {got!r}")
            else:
                print("Checked 1 supported array input")
            # Unsupported inputs must fail explicitly with no partial JS.
            source = Path(output) / "unsupported.ts"
            loop = (
                'interface Id { tag: "id"; note?: string; } interface Qualified { tag: "qualified"; left: Name; } '
                'type Name = Id | Qualified; declare function next(): boolean; declare function qualify(n: Name): Qualified; '
                'function parse(first: Id) { let name: Name = first; '
            )
            unsupported = (
                'declare const part: { kind: "a"; flags: number } | { kind: "b"; readonly flags: number }; '
                'part.flags |= 1;',
                loop + 'if (!name.note) return; while (next()) { name = qualify(name); } '
                'if (name.tag === "id") name.note.nope; }',
                loop + 'while (next()) { if (name.tag === "qualified") { const left = name.left; name = left; continue; } '
                'name = qualify(name); } }',
                loop + 'outer: while (next()) { while (name.tag === "qualified") { if (next()) continue outer; '
                'const left = name.left; name = left; } name = qualify(name); } }',
                "const xs = new C(...a);", "function f() { return 1;", "let n: Date = 2;",
                "let b: boolean = false; try { b = true; } finally {} const v: true = b;",
                "declare enum E { A = 0, B = 1 } let e: E; e = E.A; while (true) { const a: E.A = e; e |= E.B; }",
                "declare enum E { A = 0, B = 1 } let e: E; e = E.A; while (true) { e |= E.B; break; }",
                "declare enum E { A = 0, B = 1, C = 2 } function f(t: number) { let e = E.A; "
                "loop: while (true) { switch (t) { case 0: e = E.C; break loop; default: e = E.B; break; } } return e; }",
                "declare enum E { A, B } declare const xs: E[]; let e = E.A; for (const x of xs) e |= e + x;",
                "declare enum E { A, B } declare function stopNow(): never; declare const xs: E[]; "
                "let e = E.A; for (const x of xs) { stopNow(); e |= x; } const initial: E.A = e;",
                "declare enum E { A, B } declare function use(item: E): void; declare const xs: E[]; "
                "let e = E.A; for (const x of xs) { use(e); e |= x; }",
                "declare enum E { A, B } declare const xs: E[]; function f(k: E) { let e = E.A; "
                "switch (k) { case E.A: return; case E.B: return; } for (const x of xs) e |= x; const a: E.A = e; }",
                "declare enum E { A, B } function f() { let e = E.A; (() => { e |= E.B; return e; })(); return e === E.B; }",
                "declare enum E { A, B } function f(c: boolean) { let e = E.A; (() => { if (c) { e = E.B; return; } })(); return e; }",
                "declare enum E { A, B } function f(c: boolean) { let e = E.A; (() => { while (true) { if (c) return; e |= E.B; } })(); return e; }",
                "declare enum E { A, B } function f(c: boolean) { let e = E.A; (() => { while (true) { if (c) return; (() => { e = E.B; })(); } })(); const x: E.A = e; }",
                "declare enum E { A, B } function f(c: boolean) { let e = E.A; (() => { try { if (c) return; } finally { e = E.B; } })(); return e; }",
                "declare enum E { A, B } let e = E.A; ((x: E) => { const y: E.B = e; })(e = E.B);",
                "declare enum E { A, B, C } declare const xs: E[]; function f() { let e = E.B; for (const x of xs) e &= x; "
                "if (e === E.C) {} if (e === E.A) { e &= E.B; type T = typeof e; const a: T = E.C; } }",
                "declare function ready(): boolean; const one = 1; const value: false | 1 = ready() && one;",
                "declare function ready(): boolean; declare const c: boolean; const k = c ? 1 : 2; const v: false | 1 | 2 = ready() && k;",
                "declare function text(x: unknown): x is string; declare function next(): boolean; "
                "declare let b: { a: { x: string | number } }; declare const other: { x: string | number }; "
                "if (text(b.a.x)) while (next()) { const stale: string = b.a.x; b.a = other; }",
                "declare function text(x: unknown): x is string; declare let b: { a?: { x: string | number } }; "
                "if (b.a && text(b.a.x)) { const s: string = b.a.x; }",
                "declare function text(x: unknown): x is string; "
                "function read(this: { a: { x: string | number } }) { try { if (text(this.a.x)) {} } finally {} }",
                "declare function text(x: unknown): x is string; declare const x: unknown; let y: unknown; "
                "if (text(x) && text(y) && (y = 1) === 1) { const s: string = y; }",
                "interface Base { sub: { x: number; note?: string }; } declare const a: Base | undefined; "
                "declare const b: { sub: { x: number } } | { sub: { x: number; n: number } }; "
                "const note = (a || b).sub.note;",
                "class A { x = 1; } class B { x = 1; y = 2; } class C { x = 1; z = 3; } "
                "declare const a: A | undefined, bc: B | C; const r = a || bc; "
                'if ("y" in r) { const yy: number = r.y; }',
                "interface V { valueOf(): boolean; } declare const n: number, v: V; "
                "const r = n > 0 || v; if (r === true) { const t: true = r; }",
                "declare const a: number[]; let x: number; if (a.length && (x = 1) === a[0]) { const n: number = x; }",
                "function f(limit: number | undefined, n: number | undefined) { if (limit && n && n >= limit) {} }",
                "function f(flags: number, info: { inner: { enabled: boolean } }) { "
                "if (flags & 1 && info.inner.enabled) { const t: true = info.inner.enabled; } }",
                "function f(flags: number, arr: { enabled: boolean }[]) { "
                "if (flags & 1 && arr[0].enabled) { const t: true = arr[0].enabled; } }",
                "interface P { [k: string]: number; a: number; } declare const p: P | undefined; "
                "declare const u: { a: number; b: number } | { a: number; c: number }; const s: string = (p || u).b;",
                "interface Box<T> { value: T; } declare const g: new <K, A extends any[]>(x: K, ...r: A) => Box<A>; "
                "const t: new (x: number) => Box<[string]> = g;",
                'function write(obj: { a?: string; b?: string } | number, key: "a" | "b") { '
                'if (typeof obj !== "number") { obj[key] = "ok"; const s: string = obj[key]; } }',
                "declare function visit<T, U>(value: T, f: (x: T, key: string) => U): U; "
                "declare function visit<T, U>(value: T, f: (x: T, key: number) => U): U; "
                "const result = visit(1, (x, key) => key);",
            )
            for snippet in unsupported:
                source.write_text("const ok = 0;\n" + snippet)
                result = subprocess.run([args.compiler.resolve(), source], capture_output=True)
                if (result.returncode != 1 or result.stdout
                        or not re.match(rb"2:\d+ unsupported: ", result.stderr)):
                    print(f"Expected rejection of {snippet!r}, received {result}")
                    failures += 1
            print(f"Checked {len(unsupported)} unsupported inputs")
    print(f"{len(all_sources)} fixtures, {failures} failures")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
