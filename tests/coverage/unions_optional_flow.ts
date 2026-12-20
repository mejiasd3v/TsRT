interface Entry {
    label?: string;
    count: number;
}
type Key = (string | number) | null | undefined;
type StringOrNumber = string | number;

function formatKey(key: Key): string {
    if (key == null) return "missing";
    if (typeof key !== "string") {
        const numeric: number = key;
        return "number " + numeric;
    } else {
        const count: number = key.length;
        return key + count;
    }
}

function label(entry: Entry, fallback: { label?: string }): string {
    if (entry.label !== undefined) return entry.label;
    const value = fallback.label;
    if (value === undefined) return "missing";
    {
        const value = 2;
        const copy: number = value;
    }
    return value;
}

function read(o: { data?: { length: number } }): number {
    if (o.data === undefined) return 0;
    return o.data.length;
}

function infer(key: StringOrNumber) {
    if ("string" === typeof key) return key;
    return key + 1;
}

type Shape = { kind: "circle"; radius: number } | { kind: "square"; size: number };
function measure(shape: Shape): number {
    if (shape.kind === "circle") return shape.radius;
    return shape.size;
}

const choice: Shape = { kind: "square", size: 2 };
const size: number = choice.size;
const measured = measure({ kind: "circle", radius: 2 });
const entry: Entry = { count: 1 };
const present: Entry = { count: 2, label: undefined };
const result = label(entry, present);
const array: (number | string)[] = [1, "two"];
const inferred = [1, "two", null, undefined];
const part: Key = inferred[0];
const value: number | string = infer(array[0]);
const formatted = formatKey(value);
const initial: Key = "start";
const lengthOfInitial: number = initial.length;
