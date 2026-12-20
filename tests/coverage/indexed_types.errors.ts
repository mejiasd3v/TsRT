interface Negative { value: -1; }
const positive: Negative = { value: 1 };
const different: -0.5 = -0.6;
let wide = -1;
const sentinel: -1 = wide;
interface A { x: 1; optional?: string }
interface B { x: 2; z: boolean }
type Missing = A["missing"];
type MissingInUnion = (A | B)["z"];
type NoStringIndex = A[string];
type InvalidKey = A[boolean];
type InvalidNull = A[null];
type Unknown = unknown["x"];
type NegativeIndex = [number][-1];
type OutOfBounds = [number][2];
type StringKey = [number]["2"];
type FractionalIndex = [number][0.5];
type IndexBad<T,K> = T[K];
type IndexGood<T,K extends keyof T> = T[K];
type WrongKey = IndexGood<{x:number},"y">;
const wrongValue: IndexGood<A, "x"> = 2;
const optional: A["optional"] = 1;
const wrongKey: keyof A = "other";
function get<T, K extends keyof T>(object: T, key: K): T[K] { return object[key]; }
get({ name: "ok", size: 2 }, "unknown");
const wrongGet: boolean = get({ name: "ok", size: 2 }, "name");
