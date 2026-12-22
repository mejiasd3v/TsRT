interface Entry { pos: number; }
declare const entries: Entry[] | undefined;
declare const pos: number;
const visible = entries && entries.length && pos !== entries[0].pos && pos > 0;
const ok: boolean | 0 | undefined = visible;
const missingZero: boolean | undefined = visible;
const missingEntries: boolean | 0 = visible;
if (entries && entries.length && entries[0].pos !== pos) {
    const first: number = entries[0].pos;
    const wrong: string = entries[0].pos;
}

declare enum Flags { None, Private, Public }
declare enum Kind { Name, Value }
interface NodeInfo { flags: Flags; kind: Kind; }
interface Named extends NodeInfo { active?: boolean; }
function effectiveFlags(node: NodeInfo, modifiers: Flags[]) {
    let flags = Flags.None;
    for (const modifier of modifiers) flags |= modifier;
    const enabled = node.flags & Flags.Private || (node.kind === Kind.Name && (<Named>node).active);
    const missingFallback: number = enabled;
    const missingMask: boolean | undefined = enabled;
    if (enabled) flags |= Flags.Public;
    return flags;
}
declare const item: { active: boolean; flags: number };
let stored: number | boolean;
stored = item.flags & 8 || (item.active === false && item.active);
const alsoFalse: number | false = stored;
const incomplete: number = stored;
if (item.flags ^ 2 || (item.active === true && item.active)) {
    const maybe: true = item.active;
} else {
    const off: false = item.active;
}

declare const info: Named;
if (info.flags & Flags.Public || (info.active === true && info.active)) {
    const maybeActive: true = info.active;
} else {
    const inactive: false | undefined = info.active;
    const definitelyFalse: false = info.active;
}

const compared = item.flags & 4 || (true != item.active && item.active);
const alwaysMaskOrFalse: number | false = compared;
const neverMaskOrTrue: number | true = compared;

interface NameInfo { kind: Kind.Name; active: boolean; data: string; }
interface ValueInfo { kind: Kind.Value; active?: boolean; data: number; }
declare const entry: NameInfo | ValueInfo;
const masked: number | boolean = item.flags & 1 || (entry.kind === Kind.Name && entry.active);
if (entry["kind"] === Kind.Value && entry.active) {
    const data: number = entry.data;
    const wrong: string = entry.data;
}
declare function take(value: boolean): void;
if (pos === 1 && info.active) {
    take(info.active);
    const selected: true = info.active;
}
if (item.flags & 1 || (info.active !== undefined && info.active)) {
    const maybe: true = info.active;
} else {
    const absentOrOff: false | undefined = info.active;
}
function genericFlag<T extends boolean>(source: T | false) {
    let result: boolean | undefined;
    result = source;
    const wrong: false = result;
}

if (pos === 1 && item.active && item.flags === 2) {
    const first: 1 = pos;
    const on: true = item.active;
    const last: 2 = item.flags;
    const wrong: false = item.active;
}
declare const source: { text: string } | { count: number };
if ("text" in source && entry.kind === Kind.Value) {
    const label: string = source.text;
    const data: number = entry.data;
    const wrong: string = entry.data;
}
let count = 0;
if ("text" in source && pos === 1 && item.active && (count = 1) > 0) {
    const first: 1 = pos;
    const on: true = item.active;
    const wrong: false = item.active;
}
declare function run(callback: () => void): void;
function captureFlag(value: boolean) {
    if ("text" in source && value) {
        run(() => take(value));
    }
}

function trimLines(lines: string[], next: string[]) {
    const end = lines.length && (lines[lines.length - 1] === "\n" || lines[lines.length - 1] === "\r");
    const result: 0 | boolean = end;
    const alwaysBoolean: boolean = end;
    while (lines.length && (lines[0] === "\n" || lines[0] === "\r")) {
        const first: "\n" | "\r" = lines[0];
        const other: "\n" | "\r" = lines[1];
        lines.shift();
    }
    if (lines.length && (lines[0] === "\n" || lines[0] === "\r")) {
        lines = next;
        const stale: "\n" | "\r" = lines[0];
    }
    if (lines.length && (lines[0] === "\n" || lines[0] === "\r")) {
        const index = 0;
        const alias = index;
        lines[alias] = "changed";
        const stale: "\n" | "\r" = lines[0];
    }
}

function checkIndexIdentity(lines: string[]) {
    if (lines[-0] === "a") { const direct: "a" = lines[0]; }
    const zero = -0;
    if (lines[zero] === "a") { const cached: "a" = lines[0]; }
    const index: any = 0;
    const alias = index;
    if (lines[alias] === "a") { const indirect: "a" = lines[0]; }
    const key: string = "0";
    if (lines[0] === "a") {
        const result: string = lines[key]++;
        const stale: "a" = lines[0];
    }
}

interface Table { size: number; }
interface SymbolRecord { exports?: Table; members: Table; }
function updateTable(flags: Flags, target: SymbolRecord, declarations: Entry[] | undefined, enabled: boolean) {
    if (flags & Flags.Public && !target.exports) {
        const absent: undefined = target.exports;
        target.exports = { size: 0 };
    }
    const test = flags & Flags.Private && !target.members;
    const precise: 0 | false = test;
    let fixed = test as typeof test;
    fixed = true;
    if (typeof test === "number") {
        const zero: typeof test = 0;
        const invalid: typeof test = false;
    }
    const wrong: 0 | true = test;
    let mutable = test;
    const initial: 0 | false = mutable;
    let copy = mutable;
    copy = true;
    const snapshot = { mutable };
    snapshot.mutable = true;
    mutable = true;
    mutable = 5;
    let asserted = test!;
    asserted = true;
    let mixed = enabled ? test : 1;
    mixed = true;
    const choice = enabled ? test : "off";
    if (typeof choice === "string") {
        const label: string = choice;
    }
    let joined = choice;
    joined = true;
    let [item] = [test];
    item = true;
    const stored = { test, value: flags & Flags.Private && !target.members };
    stored.test = true;
    stored.value = true;
    const spread = { ...target, test };
    spread.test = true;
    const results = [test];
    results.push(true);
    if (declarations && declarations.length && (enabled || (flags === Flags.None && !target.exports))) {
        const first: Entry = declarations[0];
        const maybe: Table = target.exports;
    }
}

function setDefault(row: SymbolRecord, flags: Flags, value = flags & Flags.Public && !row.members) {
    value = true;
}
setDefault({ members: { size: 1 } }, Flags.Private, true);

interface Value { size: number; }
declare function enabled(): boolean;
declare function find(): Value | undefined;
declare function getValue(): Value;
declare function isPresent(value: Value | undefined): value is Value;
declare function deny(): true;
function guard(flags: number, tag: number, value: Value | undefined, opt?: boolean) {
    const mask = flags & 2;
    if (tag === 1 || (tag === 2 && mask)) {
        const unexpected: Value = value;
    }
    if ((!enabled() && (mask || flags & 4)) || opt) {
        const stillOptional: true = opt;
    } else {
        const off: false | undefined = opt;
        const wrong: true = opt;
    }
    if (!(flags & 1) && tag & 8 && isPresent(value)) {
        const found: Value = value;
        const invalid: string = value.size;
    }
    const result = flags & 2 && !enabled() && !!find();
    const wrong: boolean = result;
    const valid: 0 | boolean = result;
    const known = flags & 2 && !!getValue();
    const present: 0 | true = known;
    const notPresent: 0 | false = known;
    const skipped = flags & 2 && !deny() && !!getValue();
    const absent: 0 | false = skipped;
    const invalid: 0 | true = skipped;
    let mutable = skipped;
    mutable = true;
}

function modeChecker() {
    let strict: boolean;
    function setMode(value: boolean) {
        strict = value;
    }
    function check(flags: number) {
        if (strict && flags & 8) {
            const on: true = strict;
            const wrong: false = strict;
            return;
        }
        const off: false = strict;
        const alsoWrong: true = strict;
    }
    return check;
}

declare function useTrue(value: true): number;
function checkUnreachable(flag: boolean, value: Value | undefined, flags: number) {
    const report = !flag && !(flags & 4) && (value === undefined || flags & 8 || find());
    const measured: boolean | number | Value | undefined = report;
    const wrong: boolean = report;
    if (value === undefined || flags & 8 || find()) return;
    const found: Value = value;
    const missing: undefined = value;
    if (flag && (flags > 0 || useTrue(flag) & 8 || find())) {
        const bad: false = flag;
    }
    flag = true;
    const later = () => useTrue(flag);
    flag = false;
    const reset: false = flag;
    const stable = (): false => flag;
}

function writeFlag(flag: boolean, other: boolean) {
    while (flag) flag = false;
    if (other) flag = true;
    else flag = true;
    const exact: true = flag;
    const inferred = () => flag;
    const widened: true = inferred();
    const values = [flag];
    const array: true[] = values;
    return flag;
}
const returned: true = writeFlag(false, true);

declare function nextFlag(): boolean;
declare function identity<T>(arg: T): T;
declare function choose<T>(first: T, second: T): T;
function maskAfterWrite(flag: boolean, flags: number, other: boolean) {
    flag = true;
    const r = flag && (flags > 0 || useTrue(flag) & 8 || find());
    const report: true | number | Value | undefined = r;
    const skipped: false = !flag && (flags > 0 || flags & 8 || find());
    if (!flag) {
        const unreachable: never = flag;
    }
    let conditional = nextFlag() ? flag : 0;
    conditional = false;
    let copy = identity(flag);
    copy = false;
    other = nextFlag() ? flag : flag;
    const narrowed: true = other;
    let mutable = other;
    mutable = false;
    const values = [nextFlag() ? flag : 1];
    values[0] = false;
    const literal: true = true;
    let fixed = choose(flag, literal);
    fixed = false;
    while (nextFlag()) flag = nextFlag();
    const changed: true = flag;
}

declare enum ModuleKind { None = 0, Common = 1, Modern = 2 }
function checkMode(mode: ModuleKind, current: Entry, other: Entry, bits: number, entry?: Entry) {
    if (mode && (current || other)) {
        const on: ModuleKind.Common | ModuleKind.Modern = mode;
        const off: ModuleKind.None = mode;
    }
    if (mode && (entry || other) || bits & 1) {
        const any: ModuleKind = mode;
        const maybeOff: ModuleKind.Common | ModuleKind.Modern = mode;
    }
    if (entry && (bits & 4 || ((bits & 1 || bits & 2) && (bits & 3) === 3))) {
        const inside: Entry = entry;
        const invalid: string = entry.pos;
    }
    const outside: Entry = entry;
}

declare function isCurrent(entry: Entry): boolean;
function requireCurrent(entry?: Entry) {
    if (!(entry && entry.pos & 1 && isCurrent(entry))) return;
    const pos: number = entry.pos;
    const invalid: undefined = entry;
}

function formatText(limit: number | undefined, text: string) {
    if (limit && text && text.length >= limit) {
        const size: number = limit;
        const wrong: undefined = limit;
    } else {
        const skipped: number = limit;
    }
}

interface FormatInfo { enabled?: boolean; }
function formatNode(flags: number, info: FormatInfo) {
    if (flags & 1 && !(flags & 2)) {
        const wrong: boolean = flags;
    }
    if (flags & 1 && info.enabled) {
        const on: true = info.enabled;
    } else {
        const off: false | undefined = info.enabled;
    }
}

function readFlag(flags: number, info: {}) {
    if (flags & 1 && (info as FormatInfo).enabled) {
        const stillOptional: true = (info as FormatInfo).enabled;
    }
}
