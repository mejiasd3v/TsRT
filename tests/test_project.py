#!/usr/bin/env python3
"""Exercise the native project entry point against independent TypeScript."""

import argparse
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


def run(compiler, cwd, *args):
    return subprocess.run(
        [compiler, *args], cwd=cwd, stdin=subprocess.DEVNULL,
        text=True, capture_output=True, timeout=30,
    )


def compare(native, oracle, status):
    assert native.returncode == oracle.returncode == status, (native, oracle)
    assert native.stderr == oracle.stderr == "", (native, oracle)
    assert DIAGNOSTIC.findall(native.stdout) == DIAGNOSTIC.findall(oracle.stdout), (native, oracle)


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--tsc", type=Path, default=Path(__file__).parent / "node_modules/.bin/tsc")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    # Keep an installed tsc launcher path intact when it is a package-manager shim.
    tsc = args.tsc.absolute()
    oracle_version = run(tsc, Path.cwd(), "--version")
    assert oracle_version.stdout.strip() == "Version 7.1.2", oracle_version

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        project = root / "pkg"
        put(root / "config/base.json", """\
{
  // Resolve both roots and excludes from the config that defines them.
  "files": ["../common/globals.d.ts"],
  "include": ["../pkg/source/**/*.ts"],
  "exclude": ["../pkg/source/ignored"],
  "compilerOptions": {
    "noLib": true, "types": [], "declaration": true, "sourceMap": true,
    "incremental": true, "outDir": "../out",
  },
}
""")
        put(project / "tsconfig.json", '{"extends":"../config/base","exclude":["source/ignored"]}')
        put(root / "common/globals.d.ts", GLOBALS)
        put(project / "deps/number.ts", "const total: number = 42")
        first = project / "source/a.ts"
        second = project / "source/nested/z.ts"
        # Separate parsing preserves the first file's EOF before a leading '('.
        put(first, '/// <reference path="../deps/number.ts" />\n(total);\n')
        put(project / "source/zz.ts", "const nestedInput: string = 'valid';\n")
        # A directly included file is processed before children of its directory.
        put(second, "const label: string = nestedInput;\n")
        put(project / "source/a.d.ts", "this shadowed declaration must not be loaded !")
        put(project / "source/ignored/fail.ts", "this is not TypeScript !")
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

        missing = run(compiler, root, "-p", "pkg", "--noEmit", "--pretty", "false", "--incremental", "true")
        assert missing.returncode == 1 and "requires --incremental false" in missing.stderr, missing
        put(first, '/// <reference path="../deps/missing.ts" />\nconst first = 1;\n')
        missing = run(compiler, root, "-p", "pkg", *FLAGS)
        assert missing.returncode == 1 and missing.stdout == "" and "missing.ts" in missing.stderr, missing

        put(first, '/// <reference types="node" />\nconst first = 1;\n')
        unsupported = run(compiler, root, "-p", "pkg", *FLAGS)
        assert unsupported.returncode == 1 and "unsupported triple-slash" in unsupported.stderr, unsupported
        put(first, "export const external = 1;\n")
        external = run(compiler, root, "-p", "pkg", *FLAGS)
        assert external.returncode == 1 and external.stdout == "" and "a.ts(1,1)" in external.stderr, external

        put(project / "tsconfig.json", '{"extends":"../config/base","compilerOptions":{"strictNullChecks":false}}')
        put(first, '/// <reference path="../deps/number.ts" />\nconst first = total;\n')
        unsupported = run(compiler, root, "-p", "pkg", *FLAGS)
        assert unsupported.returncode == 1 and unsupported.stdout == "" and "strictNullChecks" in unsupported.stderr, unsupported

        put(project / "tsconfig.json", '{"extends":"../config/base","exclude":["source/ignored"]}')
        put(first, 'const explicitKey: PropertyKey = "key";\n')
        unsupported = run(compiler, root, "-p", "pkg", *FLAGS)
        assert unsupported.returncode == 1 and "PropertyKey without a project declaration" in unsupported.stderr, unsupported

        put(project / "tsconfig.json", '{"compilerOptions":{"noLib":true},"files":["source/a.ts"]}')
        put(first, "const first = 1;\n")
        missing_globals = run(compiler, root, "-p", "pkg", *FLAGS)
        oracle_globals = run(tsc, root, "-p", "pkg", *FLAGS)
        assert missing_globals.returncode == oracle_globals.returncode == 2, (missing_globals, oracle_globals)
        assert missing_globals.stdout == oracle_globals.stdout, (missing_globals, oracle_globals)

    print("Project CLI passed source discovery, cross-file checks, diagnostics and no-emit cases")


if __name__ == "__main__":
    main()
