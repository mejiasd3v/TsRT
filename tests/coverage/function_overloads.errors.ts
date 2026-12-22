function get(x: "s"): string;
function get(x: 0): number;
function get(x: true): boolean;
function get(x: string | number | boolean): string | number | boolean { return x; }
let fail = get("hidden implementation");
let wrongResult: number = get("s");
let missing = get();
let excess = get("s", 1);
declare function sparse(x: number): number;
declare function sparse(a: string, b: string, c: string): string;
let badAtTwo = sparse("x", "y");
let badFirst = sparse(false);
let invalidTypeArg = get<number>(0);
declare function multiType<K, V>(k: K, v: V): K;
declare function multiType<T>(t: T): T;
let badCount = multiType<number, string, boolean>(0, "x");

interface Entry { name: string; }
interface Table<T> { first: T; }
declare function visit<T, U>(table: Table<T>, callback: (item: T, key: string) => U): U;
declare function visit<T, U>(table: Table<T>, callback: (item: T, key: number) => U): U;
declare const entries: Table<Entry>;
const label = visit(entries, item => item.name);
const text: string = label;
const wrongLabel: number = label;
const badProperty = visit(entries, item => item.absent);
const recovered: boolean = badProperty;

declare function choose<T, U>(source: T, count: number, fn: (x: T, key: number) => U): U;
declare function choose<T, U>(source: T, count: number, fn: (x: T, key: string) => U): U;
declare const entry: Entry;
const failed = choose(entry, false, item => item.name);
const noInference: string = failed;
const withContext: number = choose(entry, false, item => item.name);
const failedObject: {} = failed;
const entireDomain: {} | null | undefined = failed;
type NonNull = {};
const viaAlias: (NonNull & {}) | null | undefined = failed;
interface Empty {}
const namedDomain: Empty | null | undefined = failed;
const nested = choose(entry, false, () => n => n);
const badNested: (n: number) => number = nested;

const labelKind: "a" | "b" = visit(entries, item => "a");
const literalFlag: true = visit(entries, item => true);
const handler: { f: (n: number) => number } = visit(entries, item => ({ f: n => n }));
function readKind(): "a" | "b" { return visit(entries, item => "a"); }
declare function takeKind(kind: "a" | "b"): void;
takeKind(visit(entries, item => "b"));
const wrongKind: "a" | "b" = visit(entries, item => "other");
