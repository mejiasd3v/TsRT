interface PinnedArrayConstructor {
    isArray(arg: any): arg is any[];
}
interface PinnedArray<T> {
    filter<S extends T>(predicate: (value: T, index: number, array: T[]) => value is S, thisArg?: any): S[];
}
declare const pinnedArray: PinnedArrayConstructor;
declare const values: PinnedArray<string | number>;
function declaredString(x: unknown): x is string { return typeof x === "string"; }
type Picked = { name: string };
function isPicked(value: Picked | number): value is Picked { return typeof value !== "number"; }
function publicPatterns(x: any, node: Picked | number): void {
    if (pinnedArray.isArray(x)) { let items: any[] = x; }
    let one: string[] = values.filter(declaredString);
    let two: string[] = values.filter((x): x is string => typeof x === "string");
    let three: string[] = values.filter<string>(declaredString);
    if (isPicked(node)) { let name: string = node.name; } else { let z: number = node; }
}

declare function text(x: unknown): x is string;
declare const x: unknown, y: unknown;
if (text(x) && text(y)) { const s: string = y; }
