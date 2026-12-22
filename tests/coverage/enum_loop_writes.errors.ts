declare enum Bits { Reset = 0, Text = 1, Number = 2 }
declare enum Other { Zero, First }
function makeScanner(input: number) {
    let flags: Bits;
    return function scan(more: boolean) {
        flags = Bits.Reset;
        while (true) {
            switch (input) {
                case 0:
                    flags |= Bits.Number;
                    continue;
                case 1:
                    flags = Bits.Text;
                    break;
                case 2:
                    flags &= Bits.Text;
                    flags ^= Bits.Number;
                    flags |= "oops";
                    return true;
                case 3:
                    flags = Other.First;
                    return false;
            }
            if (more) continue;
            return false;
        }
        const stale: Bits.Reset = flags;
    };
}
const bad: string = makeScanner(0)(true);

function collect(values: Bits[] | undefined) {
    let flags = Bits.Reset;
    const initial: Bits.Reset = flags;
    const wrongInitial: typeof flags = Bits.Text;
    if (values) {
        for (const value of values) {
            flags |= value;
        }
    }
    const stale: Bits.Reset = flags;
    const updated: typeof flags = Bits.Text;
    if (flags === Bits.Text) {
        const text: Bits.Text = flags;
        const wrong: typeof flags = Bits.Reset;
    }
    flags = Bits.Number;
    const changed: Bits.Number = flags;
    return flags;
}
const wrong: Bits.Text = collect([]);

function callbacks() {
    let unchanged = Bits.Reset;
    const read = () => unchanged;
    const initial: Bits.Reset = read();
    let flags = Bits.Reset;
    return () => {
        const stale: Bits.Reset = flags;
        flags |= Bits.Number;
    };
}

function scopedCallbacks(n: number) {
    switch (n) {
        case 1:
            let mode = Bits.Text;
            const read = () => mode;
            const text: Bits.Text = read();
    }
    for (let i = 0, flag = Bits.Number; i < n; i++) {
        const read = () => flag;
        const value: Bits.Number = read();
    }
}

let globalMode = Bits.Reset;
const readGlobal = () => globalMode;
const globalInitial: Bits.Reset = readGlobal();
const accept = (mode: typeof globalMode) => mode;
accept(Bits.Text);
(() => {
    const reset: Bits.Reset = globalMode;
    const bad: typeof globalMode = Bits.Text;
})();

function setters() {
    let mode = Bits.Reset;
    const set = (next: typeof mode) => { mode = next; };
    set(Bits.Text);
    let local: Bits = Bits.Reset;
    return () => {
        type Setter = (x: typeof local) => void;
        const change: Setter = () => {};
        change(Bits.Text);
        (() => { mode = Bits.Text; })();
        const text: Bits.Text = mode;
    };
}

const api = (() => {
    function start() { globalMode = Bits.Text; }
    return { start };
})();
const stillReset: Bits.Reset = globalMode;
(() => { globalMode |= Bits.Number; })();
const stale: Bits.Reset = globalMode;

function visit(kind: Bits, ready: boolean) {
    if (kind === Bits.Reset) return;
    const read = () => kind;
    read();
    let mode = Bits.Reset;
    (() => {
        if (!ready) return;
        mode = Bits.Text;
    })();
    const uncertain: Bits.Text = mode;
    if (mode === Bits.Reset) {
        ((previous: Bits.Reset) => { mode = Bits.Number; })(mode);
        const changed: Bits.Number = mode;
    }
}

function exit(ready: boolean) {
    let mode = Bits.Reset;
    (() => {
        if (ready) return;
        mode = Bits.Text;
        throw 0;
    })();
    const initial: Bits.Reset = mode;
}

function captureAfterWrite() {
    let mode = Bits.Reset;
    return (mode = Bits.Text, () => { const text: Bits.Text = mode; });
}

function capture() {
    let mode = Bits.Reset;
    return () => class {
        constructor() { const unknown: Bits.Reset = mode; }
        read(): Bits.Reset { return mode; }
    };
}

function nonReturningWrites(ready: boolean) {
    let mode: Bits = Bits.Reset;
    if (ready) {
        ((initial: Bits.Reset) => { while (true) { mode |= Bits.Text; } })(mode);
    }
    const afterLoop: Bits.Reset = mode;
    (() => { if (ready) return; (() => { mode = Bits.Number; throw 0; })(); })();
    const afterThrow: Bits.Reset = mode;
    const wrong: Bits.Number = mode;
    (() => { mode = Bits.Text; throw 0; })();
    const unreachable: Bits.Text = mode;
}

function classify(mode: Bits) {
    let saved = Bits.Reset;
    switch (mode) {
        case Bits.Reset: return 0;
        case Bits.Text: return 1;
        case Bits.Number: return 2;
        default:
            const initial: Bits.Reset = saved;
            const exhaustive: never = mode;
            return exhaustive;
    }
}

function requireValue(value: string | number) {
    if (typeof value === "string") {
        const requireString = (x: string = (() => { throw 0; })()) => x;
        requireString(value);
    }
    const invalid: number = value;
}
const deferred = (): number => { later; };
const later = (() => { throw 0; })();

function afterCases(kind: Other) {
    let mode = Bits.Reset;
    switch (kind) {
        case Other.Zero: return mode;
        case Other.First: return mode;
    }
    const initial: Bits.Reset = mode;
    return initial;
}

function afterDefault(kind: Other) {
    let mode = Bits.Reset;
    switch (kind) {
        case Other.Zero: return mode;
        case Other.First: return mode;
        default: const exhaustive: never = kind;
    }
    const initial: Bits.Reset = mode;
    return initial;
}

function afterBreaks(kind: Other) {
    let mode = Bits.Reset;
    while (true) {
        switch (kind) {
            case Other.Zero: return mode;
            case Other.First: return mode;
            default:
                out: { break out; }
                const inside: Bits.Reset = mode;
        }
        break;
    }
    const outside: Bits.Reset = mode;
    return outside;
}

interface Part<T> { kind: T; flags: Bits; }
type PartUnion = Part<"a"> | Part<"b">;
function setFlags(parts: PartUnion[]) {
    for (const part of parts) {
        part.flags |= Bits.Text;
        const flags: Bits = part.flags;
        const invalid: string = flags;
        part.flags |= "bad";
    }
}

function updateSelected(part: PartUnion) {
    if (part.flags === 1) {
        const first: Bits.Text = part.flags;
        part.flags |= Bits.Number;
        const stale: Bits.Text = part.flags;
    }
}

function updateGuarded(part: PartUnion, single: Part<"a">, enabled: boolean) {
    if (single.flags === 0 && enabled) single.flags |= Bits.Text;
    if (part.kind === "a" && part.flags === Bits.Text && part.flags === Bits.Number) {
        part.flags |= 1;
    }
    if (enabled && part.flags === Bits.Text && (part.flags === Bits.Number || part.flags === Bits.Reset)) {
        part.flags |= 1;
    }
}

function updateCount(part: { kind: "a"; count: number } | { kind: "b"; count: number }) {
    const one = 1;
    if (part.count === one && part.count !== 1) part.count += 2;
    if (part.count === Other.First) {
        part.count++;
        const numeric: Other.Zero = part.count;
    }
}

declare enum Ambient { Computed, One = 1, Three = 3 }
function updateAmbient(part: { kind: "a"; flags: Ambient } | { kind: "b"; flags: Ambient }) {
    if (part.flags === 1 && part.flags !== 1) part.flags |= 1;
    if (part.flags !== 1) {
        const remaining: Ambient.Three = part.flags;
    }
}

function scanFlags(token: number, next: () => number) {
    let state = Bits.Reset;
    loop: while (true) {
        switch (token) {
            case 0:
                const early: Bits.Reset = state;
                break loop;
            case 1:
                if (state === Bits.Reset) {
                    state = Bits.Text;
                    break;
                }
            default:
                state = Bits.Number;
                break;
        }
        token = next();
    }
    const late: Bits.Reset = state;
    return state;
}

interface PartInfo { flags: Bits; }
declare function visitPart(part: PartInfo): void;
function collectParts(parts: PartInfo[]) {
    let flags = Bits.Reset;
    for (const part of parts) {
        visitPart(part);
        flags |= part.flags & ~Bits.Number;
    }
    const stale: Bits.Reset = flags;
    const updated: typeof flags = Bits.Text;
    return flags;
}
const oldMask: Bits.Reset = collectParts([]);
