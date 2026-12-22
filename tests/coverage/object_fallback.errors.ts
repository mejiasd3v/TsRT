interface Item { label: string; }
interface Box { item?: Item; spare?: Item; }
declare function load(): Item;
function ensure(box: Box) {
    box.item || (box.spare = load());
    const absent: Item = box.spare;
    const value = box.item || (box.item = load());
    const stored: Item = box.item;
    const wrong: number = value.label;
    return stored;
}
declare const box: Box;
const first: Item = ensure(box) || { count: 1 };
const fallback: Item = box.item || { count: 1 };
const invalid = ([1]) || [];
const direct: Item = {} || load();
const inferred = {} || load();
const missing: Item = inferred;
declare const sub: { label: string; extra: number };
declare const other: { count: number } | undefined;
const reduced = box.item || sub;
const needsExtra: typeof sub = reduced;
const needsLabel: Item = box.item || {};
const optional: Item | undefined = box.item || { label: "a", extra: 1 };
const incompatible: Item = other || { label: "a", extra: 1 };
interface Options { kind: "a" | "b"; size: 1 | 2; visit?: (n: number) => void; }
declare const options: Options | undefined;
const inferredOptions = options || { kind: "a", size: 2 };
const size: 1 | 2 = inferredOptions.size;
const valid: Options = options || { kind: "b", size: 1, visit: n => { const bad: string = n; } };
const invalidKind: Options = options || { kind: "c", size: 1 };
interface Row { id: number; label?: string; }
declare const row: Row | undefined;
const fresh = row || { id: 1 };
const label: string | undefined = fresh.label;
const stored = { id: 1 };
const named = row || stored;
const absentLabel = named.label;
const extra = row || { id: 1, active: true };
const missingLabel = extra.label;

interface Declaration { kind: number; parent?: Declaration; }
interface Identifier extends Declaration { text: string; }
interface Pattern extends Declaration { count: number; }
interface Label { text: string; }
declare function getName(): Identifier | Pattern | undefined;
declare const declaration: Declaration;
declare const alternate: Label;
const declOrName = getName() || declaration;
const base: Declaration = declOrName;
const parentOfName: Declaration | undefined = declOrName.parent;
const needText: Identifier = declOrName;
const combined = getName() || alternate;
const missingKind: Declaration = combined;
const needsBoth: Identifier | Pattern = combined;
const acceptsEither: Label | Pattern = combined;
declare const both: Identifier | Pattern;
const keep: Identifier | Pattern = both || declaration;

interface MutableDeclaration { kind: number; }
interface ReadonlyName { readonly kind: number; id: string; }
interface ReadonlyDeclaration { readonly kind: number; }
declare const mutableDeclaration: MutableDeclaration;
declare const nameOrLabel: ReadonlyName | Label | undefined;
declare const declarationOrLabel: MutableDeclaration | Label | undefined;
declare const frozen: ReadonlyDeclaration;
const namedResult = nameOrLabel || mutableDeclaration;
const frozenResult = declarationOrLabel || frozen;
if ("kind" in namedResult) namedResult.kind = 1;
if ("kind" in frozenResult) frozenResult.kind = 2;
const writable: MutableDeclaration = frozen;
writable.kind = 3;

interface Entry { initializer?: Identifier; parent: Identifier | undefined; }
declare function isName(value: Identifier | undefined): value is Identifier;
function checkEntry(entry: Entry) {
    if (entry.initializer || isName(entry.parent)) {
        const optional: Identifier = entry.initializer;
        const other: Identifier = entry.parent;
        return;
    }
    const missing: undefined = entry.initializer;
    const absent: undefined = entry.parent;
    const wrong: Identifier = entry.parent;
}

function checkMasks(entry: Entry, flags: number, name?: Identifier) {
    if (entry.initializer || name || flags & 8 || isName(entry.parent)) return;
    const init: undefined = entry.initializer;
    const missing: undefined = entry.parent;
    const wrong: Identifier = name;
}
function nestedMask(entry: Entry, flags: number) {
    if (!flags && (entry.initializer || flags & 2)) {
        const possible: Identifier = entry.initializer;
    }
    if (!entry.parent || flags & 8) return;
    const name: Identifier = entry.parent;
}
interface ModuleFlags { flags: number; enabled?: boolean; }
function checkModules(a: ModuleFlags, b: ModuleFlags) {
    if (a.flags & 8 && b.flags & 8 && a.enabled && !b.enabled) {
        const yes: true = a.enabled;
        const no: false = b.enabled;
    }
}
function repeatedMask(flags: number, name?: Identifier) {
    if (name || !name || flags & 8) return;
    const absent: never = name;
}
