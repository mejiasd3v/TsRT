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
