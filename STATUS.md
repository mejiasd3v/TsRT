# Verified release status

TsRT is an experimental TypeScript compiler written in Rattle. The Stage5 build uses `--unproved`, so no theorem covers its executable.

## Recursive types and intersections

The checker now handles direct recursive object members and arrays in selected non-generic union and intersection aliases. It distributes binary intersections over object unions with at most 32 arm pairs. Conflicting required literal or same-enum tags can eliminate an arm.

When two object types have recursive properties with the same name, the checker can reuse the intersection already being built. For example, if both `Left` and `Right` have a `parent` of their own type, `(Left & Right)["parent"]` retains both sets of members. A deferred alias can also resolve to an intersection. The checker still rejects a cycle if a conflicting tag would reduce an already referenced intersection to `never`. Two null checks in a chain such as `node.parent.parent.name` can report the same diagnostic at the same column because the checked expressions end at different positions.

References through properties and methods break the chain of `extends` edges used to detect circular inheritance. The checker still reports TS2310 for direct and mutual base cycles. Nested discriminants such as `base.next.tag` can fail to narrow `base.next`.

Recursive generic specialization remains limited. Within an object arm of a recursive union `T`, annotations such as `T | undefined`, `T[][]` and `readonly T[]` can still produce a false TS2456. For an invalid indexed cycle such as `type X = { next: X }["next"] | { a: 1 }`, TsRT reports TS2456 but omits TS2502.

An `as` or angle-bracket assertion can report a false TS2352 when a nested object literal matches a member of the target union.

An identifier that names a value namespace can be asserted as `any` with `<any>Library` or `Library as any`. This affects only the asserted expression. Later direct member reads still use the declared types. Type-only namespaces still produce TS2708 in value position. Bare namespace values and merged declarations have limited support.

For a single generic constructor assigned to a non-generic constructor, the checker infers type arguments from the target parameters, then uses the result to fill gaps. If a candidate fails its constraint, the checker uses the constraint and compares the specialized signature. When either pass finds different candidates for the same type parameter, TsRT conservatively rejects the assignment. This can produce extra TS2322 errors, as can overloads and unused type parameters. Unresolved tuple rests remain unsupported.

An intersection can refine an object or array with one fixed tuple. Explicit positions and `length` retain their declared types. Other numeric reads use the combined index signatures. Distinct tuples of equal length and multiple array constituents remain unsupported. The checker also handles equivalent inherited callbacks and forward function references in selected `typeof` annotations.

A union in an interface member can refer to a later interface that specializes a generic base while the checker is still resolving that base's constraint. The checker defers the derived symbol and checks its actual inherited members and type arguments when the declarations are available. This covers a bare, non-generic derived interface with a direct generic base.

The checker also supports selected optional callback guards and defaults, string guards with boolean or numeric results, and string-only constant template substitutions up to 1 MiB. A project can spread the default library's unaugmented `Array<T>` and `ReadonlyArray<T>` values. User-defined iterators and general template literal types remain unsupported. Diagnostics after reassigning a narrowed callback can differ from TypeScript. Comparing a constant string or template with a different literal can miss TS2367.

The checker allows selected direct assignments across exception boundaries to explicit `number`, `string` and `any` variables and to mutable strings inferred from string literals. With `strictNullChecks` off, a direct assignment like `App.settings = load()` can also update a namespace export with an explicit object type. The target must have no active flow facts. Even an earlier assignment that leaves its type unchanged can prevent another write. Boolean writes that can narrow to `true` or `false` across a try block remain unsupported.

A string literal union or string enum can select a writable property for a plain assignment when every named property has the same type. A read through the same stable key can use the assigned type. Replacing the receiver clears that fact. Writes that require intersecting different property types remain unsupported. A single enum member or literal key can still give an extra TS2322 on a later read.

A method can guard its own call in `target.record && target.record(value)` when the method returns `void` or `boolean`. An optional method can contribute `undefined` under strict null checks. After an argument count error on a single non-generic call signature, the checker keeps its declared return type so it can also check assignments of the result. A union of signatures can still lose the assignment diagnostic after TS2554.

The checker allows computed loop writes on `any` receivers with no active flow facts. With `strictNullChecks` off, a method can guard a callback using `&&`.

The checker decodes common escapes, two-digit hex and four-digit Unicode scalar escapes in literal values and template fragments. It normalizes raw template line breaks to LF while preserving the original spelling in JavaScript. Quoted property declarations support a single escape as the whole name. Mixed escaped names, surrogate escapes and escaped binding names remain unsupported. Mapped keys and `in` guards need a plain source spelling for generated strings longer than 16 UTF-8 bytes.

An element-access discriminant such as `u["t"] === "x"` can leave other members unnarrowed and cause a false TS2339. TS2322 on an object literal assigned to a union can point at the property value instead of the variable.

Non-generic callbacks with explicit return types can reference their own variable while checking the body. The checker reports incompatible conditional returns at each failing branch. A union with a single callable and primitive alternatives can supply context for a callback. Generic calls can pass selected nested method descriptors with `ThisType<any>`. Recursive inference, recursion through default parameters and ambiguous callback contexts remain unsupported.

For a union such as `type Tree<T> = T | { left: Tree<T>, right: Tree<T> }`, a direct property can refer to the same alias with one unchanged type parameter. The checker retains the argument through substitution and resolves the property on use. Changing arguments such as `Tree<T[]>` are unsupported. Returning a local variable from a generic function can lose its narrowed object type. Unguarded generic cycles report TS2456 but can omit TS2315 and TS2502.

String guards can produce an object, boolean or number. With `strictNullChecks` enabled, a possibly empty string contributes `""` to the result of `&&`. Supported `||` cases include optional callback defaults, numeric or boolean fallbacks after a string guard, and array guards with boolean alternatives. Loops can update array elements on simple receivers with no active narrowing. A recursive union can flow back to the same loop variable if its expanded members are unchanged.

In `entries && entries.length && pos > 0`, a zero length short-circuits the comparison. With strict null checks, TsRT keeps `0` in the result alongside `boolean` and any missing receiver. With null checks off, the result for this example is `boolean`. This support covers comparisons after numeric member access or arithmetic, including bitmasks. Conditional assignments inside the comparison remain limited. Saving the result in a variable can lose narrowing of the receiver or the boolean result. Conditional expressions can widen literal branches. These gaps can cause extra TS18048 or TS2322 diagnostics.

In an `if` condition, `limit && text && text.length >= limit` narrows an optional numeric limit before the comparison. A bitmask can also guard an optional boolean property or a negated mask. Comparisons on nested members after a mask can still be unsupported. The false branch can skip the property test. These rules require a condition without tracked writes.

In `flags & mask && !target.exports`, a zero bitmask preserves `0` under strict null checks. In the true branch, an optional property of type `Table` narrows to `undefined`. Negating a required object gives `false`. A `const` can keep the result `0 | false`, while an inferred mutable variable, object property or array element can hold `0 | boolean`. A condition such as `if (items && items.length && (enabled || !target.exports))` also checks the alternatives. Copying the initial value of a mutable variable keeps its current type. TsRT explicitly rejects reads that narrow this computed union to a single boolean literal, plain boolean references after numeric guards and some saved compound conditions.

In conditions such as `tag === 1 || (tag === 2 && mask)` and `(!enabled() && mask) || optionalFlag`, the checker accepts a guarded number. In the second example the false branch narrows the flag to `false | undefined` under strict null checks. In `mask & bit && !enabled() && !!find()`, a zero mask can still be the result. Support for mixed boolean and numeric expressions is partial.

In a condition such as `link && link.id && (found = table[link.id])`, the numeric key can be optional. The true branch sees the assigned object. The false branch can skip the write, so it keeps the previous initialization state. This covers a single write of the variable's declared object type. Unreachable reads skip the definite assignment error TS2454 but still undergo type checking.

The same rule applies to `lines.length && (lines[0] === "a" || lines[0] === "b")`. Inside the true branch, the checker narrows `lines[0]` to `"a" | "b"` and leaves other indices alone. Reassigning the array or writing the same index through a constant alias invalidates that narrowing. A computed index such as `lines.length - 1` is supported in these comparisons but does not retain a narrowing. Some nested groups of alternatives and dynamic indices remain unsupported.

In `flags & mask || (node.kind === Kind.Name && node.active)`, a nonzero mask contributes `number` and a failed comparison contributes `false`. An enum tag can select the union arm before the checker reads `node.active`. With strict null checks, an optional boolean on that arm also contributes `undefined`. Some optional members still require a numeric literal or an enum member in the comparison.

Tests that mix numbers and booleans or assign inside a comparison can produce extra diagnostics. A write can discard narrowing for sibling properties. In `"text" in source && pos === 1 && value`, a plain boolean variable `value` can stay `boolean` on the true branch and cause an extra TS2322.

In a condition, a numeric enum can guard an object fallback such as `mode && (current || other)`. The true branch excludes the zero member. An optional object can guard a group of bitmask tests and comparisons. A leading `!` on the whole condition preserves the checks inside it. In strict mode, a required object guarding `mask & 1 || flag` can still narrow `flag` too far on the false branch.

In a condition such as `entry.initializer || name || flags & 8 || isName(entry.parent)`, a false result means every operand was falsy. With strict null checks, the checker can narrow optional objects to `undefined` on that branch. It also checks nested alternatives under a boolean guard and boolean members after masked flags. This support applies when the condition only tests truthiness. Storing the result or assigning to a guard inside the chain can still be unsupported.

A comparison can fall back to a bitmask, then a call that returns an object or `undefined`. In `value === undefined || flags & 8 || find()`, the result can include the literal `true`, a number or the call result. If the condition fails, `value` is defined. The checker narrows boolean parameters in truthiness tests and after simple literal assignments outside loops. An inferred return or array element can widen an assigned literal to `boolean`. A closure can keep a narrowed parameter after the final write. Loop writes use the declared type. Assignments inside a mask and other fallback types can still be unsupported.

A nested function declaration can test a captured mutable boolean in a condition such as `strict && flags & 8`. The right operand and the true branch see `strict` as true. The false branch still allows either value because the mask can be zero. Captures without a known write, arrow functions and assignments inside the mask can still cause an explicit refusal.

A boolean call can guard a numeric expression such as `isBits(input) && (input.mask & 8)`. The predicate narrows the right operand. A negated call can also guard a bitmask, as in `!ready() && (flags & 4)`. With strict null checks, this result includes `false` when `ready` returns `boolean`. When the call always returns `undefined`, the result is just `number`. Numeric literal widening and general mutable boolean guards remain limited. In `isBits((box as Box).value)` the type assertion prevents the predicate from narrowing `box.value`.

A predicate can narrow a two-property path such as `node.parent.parent`. Dot access and constant string keys refer to the same property. Replacing the root or intermediate object clears the old narrowing. A `for…of` or `for…in` assignment to an existing target accounts for an empty input.

In `isNamed(node) && isIdentifier(node.name)`, both checks hold on the true branch. TsRT also keeps both facts after an early return on `!isNamed(node) || !isIdentifier(node.name)`. After a `for` or `while` loop, it combines the facts from reachable breaks and the condition exit. Comparing the whole logical expression to `true` or appending `&& false` does not narrow the object.

If `entry.initializer || isName(entry.parent)` is false, TsRT can narrow both the optional object property and the predicate argument. This applies when the expression is the whole condition. The true branch alone does not tell which test succeeded. Nested property tests and writes inside call arguments can still cause an explicit refusal.

Two predicates on separate variables can narrow both values on the true branch of `&&` or the false branch of `||`. For example, after `while (!isLeaf(a) || !isLeaf(b))` finishes by testing the condition, both values are leaves. Writes to a tested variable in the condition, larger groups of predicates, simultaneous narrowing of an intermediate property and its child, and non-null assertions on nested predicate receivers can still be unsupported.

A loop body can replace an object when the narrowing starts inside the loop. For a `while` body consisting of a single assignment such as `node = node.parent`, the checker also drops earlier property narrowings before testing the condition. This requires the variable to retain its declared object type. More complex loops can still stop when a write changes the type at loop entry.

For a local variable narrowed to one of two object types, a reachable final assignment such as `name = qualify(name)` can establish the other type for the next iteration. The checker uses the full union at the `while` condition, including the first test. The call must be direct, with one signature and an explicit return type. For a generic function such as `finish<T extends Node>(node: T, end?: number): T`, TsRT can infer the other type from one argument, a `const` with a named object type annotation that satisfies the constraint.

TsRT refuses this widening when a tracked property is missing on one arm, the condition assigns the variable, or a reachable `continue` can skip the final assignment. A call returning `never` or a compound condition that is always false can still make an unreachable assignment look reachable and cause extra type errors.

For a type parameter `T`, a `for…in` variable retains the string keys of `T` through indexing and generic calls. A write through an assertion to `any` requires a simple receiver with no active narrowing. A `while` loop can assign a subset of a variable's full declared union and merge the types from ordinary and labeled breaks with the condition exit.

A `while (true)` loop with no reachable loop break can update a narrowed numeric enum using `=`, `|=`, `&=` or `^=` if the body never reads the variable separately. The checker still checks the operands and uses the declared enum type in unreachable code after the loop. Reads, including a shadowed name, can make these writes unsupported.

A `while (true)` loop that starts with a `switch` can also read a local numeric enum and change its state. The checker tries the full enum at the start of each iteration. It accepts that type only if the initial values and assignments reaching live switch exits cover every member. A `break` that exits the loop contributes to the type after the loop. The checker supports one such state variable and a single path back from the switch. Partial sets of states, `continue` paths and further writes to the state after the switch can still stop the check.

An update such as `part.flags |= Bits.Text` can use a union of objects if every member declares the same required, writable property of type `number` or the same numeric enum. Optional, read-only, private, and differently typed properties still stop the check, as do indexed updates through a union. Comparisons in `&&` and `||` can narrow the shared property, including comparisons with an unannotated `const` initialized to a numeric literal. Contradictory comparisons can narrow the property to `never` while leaving the receiver intact. For a numeric literal test on an enum property, the equality branch keeps computed ambient members and the inequality branch excludes them. Tests of optional fields or assignments inside conditions can still produce extra TS2322 errors.

For `let flags = Bits.None`, the checker infers the numeric enum as the variable type and keeps the initial member until a write. This requires a direct member access and an initializer checked in declaration order. A `for…of` loop that declares its iteration variable can perform a single `|=`, `&=` or `^=` update to the flags. The result accounts for zero iterations. The update can follow direct calls to non-overloaded functions that return `void`. In `flags |= part.flags`, the property name does not count as a read of the accumulator. Reading the accumulator in a call argument or index, an early exit or a call that returns `never` can still cause an explicit refusal. The checker also refuses to widen a member in a loop directly after an exhaustive switch whose cases all return. An immediately invoked function can still cause an extra TS2322 if it conditionally updates the enum on that unreachable path or throws in every switch case while computing the iterable.

A local `typeof flags` query uses the member known at that statement. A deferred callback or class expression method can retain a local member after the last write, while a mutable global uses its declared enum. A directly invoked function sees the caller's current member. An early bare return can leave that member unchanged. TsRT can refuse writes to captured enums in `while (true)`, before a return, across a `finally` block, or in arguments to a directly invoked typed function. Strict type queries after a narrowed loop result is reassigned can also be unsupported. Function signatures resolved before the variable declaration can still infer a member too narrowly.

Predicates on specializations of the same unaugmented library array compare their element types. With `strictNullChecks` off, an unconstrained type parameter can satisfy `{}`. With it on, narrowing `T | ReadonlyArray<T>` against `ReadonlyArray<{}>` can still require an unsupported intersection, and assigning `unknown` to `{}` can miss TS2322. In a branch comparing keys from two unrelated generic loops, TsRT can report an extra TS2322 after TS2367.

An interface that inherits the numeric index signature of the library's `Array<T>` or `ReadonlyArray<T>` can supply an element type for a generic callback. This preserves readonly checks and the derived interface's required fields when it is the target of an assignment. If the interface inherits `[Symbol.iterator]` from the same array interface, TsRT uses the element type for `for…of` and array literal spreads. Custom iterators and call spreads on derived interfaces remain unsupported. A conditional that pairs `T[]` and the library's `ReadonlyArray<T>` with the same element type keeps the readonly view for overload selection and mutable array assignments. Inference skips closed interfaces that contain no free type parameters. Array augmentations and missing-member diagnostics remain incomplete. For example, passing a numeric indexer to a mutable array parameter can report TS2345 where TypeScript reports TS2740.

Generic overloads can infer a common callback parameter from earlier arguments, including arrays of recursive unions. Inference visits each object pair once per argument and merge mode so repeated recursive links do not multiply the work. Arrows and function expressions can select a predicate overload through a strict equality or inequality test on a literal, a discriminant or `typeof`. The callback must return one expression without falling through or reassigning the tested parameter. A block can declare a local literal constant before the return.

Overloads can agree on the parameter types a callback declares even if they differ on later parameters. For example, `entry => entry.name` can omit a key that is a string in one overload and a number in another. A rest parameter consumes all remaining positions. When the last callback and the call both return the same unconstrained type parameter, the callback body can infer that result. A declared call target can preserve literal types and type nested functions in that body. Conflicting types for a parameter the callback declares remain unsupported.

Compound guards and comparisons with a nested call returning a literal can leave the result too broad. Missing or conflicting input types can still make the callback context unsupported. After a failed call, overloads with different required argument counts can give a different recovery type. A callback with too many parameters can miss TS7006 on an earlier parameter.

For object and array defaults such as `grid.rows || (grid.rows = load())`, the checker combines the truthy path with the assigned value. A write to a different property leaves the original property optional. A boolean guard can also produce a type parameter through `&&`. Some nested fallbacks and fresh object literals targeting several union arms remain unsupported.

In `entry.id !== 0 || find()`, only `true` can carry through from the comparison. TsRT supports object fallbacks here, except when the object accepts `true` or conforms to `Boolean`. In the other direction, `token || kind === 1 || kind === 2` keeps a required object’s type with strict null checks. If the object can be absent, the result also admits a boolean. This support requires comparisons that do not refer back to the object’s binding. TsRT can still report an extra TS2322 in the false branch. It can miss that the optional token must be absent, or that a stored `Token | boolean` result cannot be `true` after a failed `=== true` test. For a named interface with a stored union as the fallback, TsRT can keep the interface type if every alternative is a subtype. This includes deferred intersections such as `Token<"end"> & Metadata`. A missing optional property or index signature, even inside another object, can prevent that simplification. TsRT explicitly rejects these unsimplified unions and class types on the left of this union fallback.

With a union on the left, `findName() || declaration` can combine several named interfaces with a stored interface on the right. With strict null checks, a required object union keeps its original type. If the left side can be absent, TsRT removes null and undefined, then drops alternatives covered by a wider interface. For example, if both possible names extend `Declaration`, the result is `Declaration`. Unrelated alternatives remain in the union. A `readonly` property prevents a mutable interface from absorbing that alternative. Ordinary assignments still allow a read-only source. This reduction excludes classes and fresh object literals.

Literal fields and callback parameters in an object default use the target type or the left operand for context. An inferred default can omit optional members of the left type when written as a fresh literal. With strict null checks off, an inferred empty array property can miss TS7018.

The checker compares unaugmented library arrays with `T[]` by element type and mutability. Tuple sources and augmented array interfaces can still give extra assignment errors. Optional mutable array targets can report TS2322 instead of TS4104.

Callables can satisfy the global library `Function` interface. A user-supplied `Function` in a `noLib` project can still give an extra TS2322. Calling a value declared as `Function` can give an extra TS2349.

When checking a generic callback, TsRT skips the search for free type parameters inside a finalized, non-generic interface declared outside a function. This lets a large recursive interface supply the callback parameter type. The checker still checks member reads and infers the callback return type.

An intersection can retain an overloaded member when both sides have structurally equal signatures in the same order, with the same overload grouping and invocation order. This includes callbacks on recursive types. Combining different overload sets remains unsupported.

When inference needs a constraint as a fallback, the checker now visits each type in the traversal once, even in recursive graphs with more than 512 types. It refuses unresolved arguments it encounters. It can miss one used only in a nested generic method's constraint and report an extra TS2345 at the call.

Both builds passed 220 fixtures and the project CLI tests against TypeScript 7.1.2. The four upstream suites had 94 exact matches and 93 explicit unsupported results. The three new matches are one input, `genericTypeAliases.ts`, present in three suites. All previous matches were retained. Both public projects still exit 1 after matching all 101 AST occurrences. A bitmask guarding a nested object and a comparison stops Compiler at `checker.ts:3084:97`. An assignment to a captured boolean inside a `try` block stops Compiler-Unions at `utilities.ts:67:13`. Neither qualifies for whole-project timing. The [earlier recursive project measurements](bench/RECURSIVE.md) use a separate synthetic workload.

## Checked scope

The compiler checks and emits a subset of TypeScript scripts. The verified subset includes ambient variables and function signatures, namespaces, numeric and quoted members, index signatures and readonly members, fixed tuples and selected bindings, structural object spread, ordinary object accessors with contextual receivers, and selected classes and control flow. It also covers typed overloads, selected generic and recursive types, conditional and mapped types, non-null assertions, and structural and nullable logical `&&`. Checked recursive forms include selected interface alias unions and intersections, and indexed discriminants on recursive interface unions. Types and ambient declarations erase during JavaScript emission.

Unsupported constructs take an explicit diagnostic exit. Current boundaries include JSX and package-based module workflows, computed or generic accessors, class or indexed spread operands, spread across multiple nonempty object arms, some mixed logical operands, and general recursive generic specialization. TypeScript target-specific transforms and library behavior are supported only in the covered cases. Use trusted local inputs.

## Command-line entry points

`build/rts-o3 FILE.ts` checks a single TypeScript script and writes JavaScript to stdout. Exit 0 means successful checking. Semantic diagnostics accompany emitted JavaScript at exit 2. Syntax and unsupported input return exit 1. Use `--parse FILE.ts 0` for the raw AST and `--check-conformance FILE.ts` for untimed checker type rows.

Project mode accepts a config file or directory. It discovers sources, resolves supported references and standard libraries, and checks the project with no emit. The same command with `--listFilesOnly` reports the file graph.

```sh
TSRT_LIB_DIR="$PWD/.tools/tsrs/crates/tsrs_vfs/libs" \
  build/rts-o3 -p path/to/tsconfig.json --noEmit --incremental false --pretty false
```

Project mode also accepts `--skipLibCheck`, `--skipDefaultLibCheck`, and `--strictBuiltinIteratorReturn` with optional boolean values. It requires the no-emit, non-incremental, plain-output flags shown above.

## Verification and benchmarks at 370d63a

The following baseline uses revision `370d63aedda2424bd7c6a2041459596849ce6ea6`. The linked parser study identifies its measured revision separately.

The paired build checks use Microsoft TypeScript 7.1.2 and TSRS `9551cbe0ec390411cd563b46068ea008ab336dfb` as independent references. Both builds pass 193 compiler fixtures and 1,858 scanner keyword cases. The AST comparison matches 369 valid and 82 malformed cases. The TypeScript upstream suites replay selected scripts with the repository's strict ES2026 flags. Exact results match exit status, diagnostic codes and positions, and any JavaScript bytes. These counts cover the four fixed suites. [Test instructions](tests/README.md)

| Suite | Exact | Explicit unsupported |
| --- | ---: | ---: |
| Default | 56 | 60 |
| Structural | 20 | 25 |
| Combined | 10 | 4 |
| Members | 5 | 7 |
| Suite entries | 91 | 96 |
| Distinct upstream paths | 90 | 93 |

The 187 suite entries represent 183 distinct paths relative to the pinned upstream test-case directory. The members suite reports names one directory higher than the other suites. Three source paths recur, with one appearing in three suites. Each occurrence of a repeated path has the same source bytes, reference flags and outcome. The historical checker benchmark retains its two known `call_spreads.ts` type-row differences. The separate untimed conformance observer and other preserved phase controls agree. The held-out sample has four exact results, three explicit unsupported results and seven classifier exclusions.

- The original **Compiler** and **Compiler-Unions** graphs contain 40 and 35 sources and share 13 libraries. TsRT matches all 101 AST occurrences across the full graphs. Across both graphs, 88 paths contain 87 byte-distinct inputs. Compiler stops at `utilities.ts:436:67` on an intersection constituent. Compiler-Unions reaches the checker nesting limit at `types.ts:628:77`. Both TsRT checkers exit 1. The references exit 2 with 43 and 41 diagnostics, respectively. Neither project qualifies for matched whole-project timing. The other 20 catalog roots have partial input evidence. TsRT completed zero eligible whole-project timing runs across the 22 roots. [Public project protocol](bench/TSRS-PUBLIC.md)
- The **supplemental public parser study** measures fresh parsing and AST traversal on those same original files. The frozen Stage5 build has a median paired TSRS/TsRT wall-time ratio of 2.12× on Compiler and 2.10× on Compiler-Unions at 16 parses per file. The report also includes single-parse and synthetic results. [Parser measurements](bench/TSRS-PUBLIC-PARSER.md)
- The **in-tree synthetic suites** measure generated workloads and preserve exact output controls. They isolate compiler phases and use their own workload sizes and repeat counts. [Benchmark suites](bench/MEMBERS.md)

Use a clean checkout at the verified revision. Build against pinned Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`. With Stage5 installed, the optimizer command uses `--unproved -O3 --whole-program --no-fallback`. The host check uses rustc 1.100.1. The test dependency lock selects TypeScript 7.1.2. [Build and test details](README.md#build-and-tests)

```sh
(cd tests && nub ci)
RATTLE="$PWD/.tools/rattle/rattle/build/stage5/rattle" THREADS=2 ./scripts/build-o3.sh
./scripts/test-host.sh
./bench/build-tsrs.sh
./bench/build-tsrs-parser.sh
python3 tests/differential.py --compiler build/rts-o3
python3 bench/bench_parser.py --diff-only --tsrs build/tsrs-parse \
  --rattle build/rts-o3 --host build/rts-host
for engine in rts-o3 rts-host; do
    python3 tests/test_keywords.py --engine "build/$engine" --tsrs build/tsrs-scan
    for suite in default structural combined members; do
        python3 tests/conformance.py --fetch --suite "$suite" --compiler "build/$engine"
    done
done
```

The adapter commands require the pinned TSRS checkout under `.tools/tsrs`. The parser and scanner comparisons use those local binaries. The test runners compare generated JavaScript as bytes.
