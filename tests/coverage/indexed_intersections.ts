interface ThisType<T> {}
interface Receiver { label: string; }
declare const marker: unique symbol;
type Accesses = { readonly [name: string]: number } & { [key: number]: 1 } & { [key: symbol]: boolean };
declare const values: Accesses;
const numeric: Accesses[number] = values[7];
const text: Accesses[string] = values.name;
const flag: Accesses[symbol] = values[marker];
values[0] = 1;
values[marker] = false;
type Writable = { readonly [name: string]: number } & { [key: string]: number };
declare const writable: Writable;
writable.label = 5;
type Context<T> = { [name: string]: { get(): string } } & ThisType<T>;
const nested: Context<Receiver> = {
    first: { get() { return this.label; } },
    second: { get: function () { return this.label; } },
};
const direct: { get(): string } & ThisType<Receiver> = {
    get() { return this.label; },
};
const explicit: { get(): number } & ThisType<Receiver> = {
    get(this: { label: number }) { return this.label; },
};
const onlyMarker: ThisType<Receiver> = { get() { return this.label; } };
