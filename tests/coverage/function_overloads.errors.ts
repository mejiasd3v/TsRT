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
