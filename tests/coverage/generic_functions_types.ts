interface GenericBox<T> {
    value?: T;
}
interface GenericPair<L, R> {
    left: L;
    right: R;
}
type NestedBox<T> = GenericBox<GenericBox<T>>;
type Wrapped<T> = { item: T; history: (T | null)[] };

function identity<T>(value: T): T {
    return value;
}

function readPair<L, R>(pair: GenericPair<L, R>): R {
    return pair.right;
}

function unwrapBox<T>(box: GenericBox<T>): T | undefined {
    return box.value;
}

function first<T>(values: T[]): T {
    return values[0];
}

function wrap<T>(item: T): Wrapped<T> {
    return { item: item, history: [item, null] };
}

function relay<T>(value: T) {
    return identity(value);
}

const literal: 12 = identity(12);
const value: string = identity<string>("text");
const pair: GenericPair<string, boolean> = { left: "name", right: true };
const right: boolean = readPair(pair);
const nested: NestedBox<number> = { value: { value: 17 } };
const outer = unwrapBox(nested);
if (outer !== undefined) {
    const inner: number | undefined = unwrapBox(outer);
    const safe: number | undefined = inner;
}
const part: string | number = first([1, "two"]);
const wrapped: Wrapped<string> = wrap<string>(value);
const item: string = wrapped.item;
const recordedHistory: string | null = wrapped.history[0];
const forwarded: boolean = relay(true);
const missing: GenericBox<number> = {};
const explicitNested = identity<NestedBox<number>>({ value: {} });
