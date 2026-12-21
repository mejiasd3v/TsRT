interface ThisType<T> {}
interface Receiver { label: string; }
type Separate = { readonly [name: string]: number } & { [key: number]: 1 };
declare const separate: Separate;
separate.name = 1;
separate[2] = 2;
type Conflict = { [name: string]: number } & { [key: string]: string };
declare const conflict: Conflict;
const neverRead: never = conflict.name;
conflict.name = 1;
type NamedConflict = { [name: string]: number } & { known: string };
declare const named: NamedConflict;
const keepNamedRead: string = named.known;
const rejectNamedWrite: NamedConflict = { known: "hello" };
const badRead: { get(): number } & ThisType<Receiver> = { get() { return this.label; } };
const badNested: { [key: string]: { get(): string } } & ThisType<Receiver> = {
    first: { get() { return this.missing; } },
};

declare function describe<T>(target: T, entries: { [key: string]: { get?(): number } } & ThisType<any>): T;
declare const target: Receiver;
const enriched = describe(target, { size: { get(this: Receiver) { return 42; } } });
const badLabel: number = enriched.label;
describe(target, { size: { get(this: Receiver) { return this.label; } } });
describe(target, { size: { get(this: Receiver) { return this.missing; } } });
