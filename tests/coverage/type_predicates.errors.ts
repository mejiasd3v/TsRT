function missing(x: unknown): y is string { return true; }
function rests(...x: string[]): x is string[] { return true; }
function binding({ x }: { x: unknown }): x is string { return true; }
function incompatible(x: string): x is number { return true; }
function wrongBody(x: unknown): x is string { return 1; }
declare function assumed(x: unknown): x is string;
declare function other(x: unknown): x is number;
declare function truth(x: unknown): boolean;
const bool: (x: unknown) => boolean = assumed;
const badBool: (x: unknown) => x is string = truth;
const badType: (x: unknown) => x is string = other;
type WrongCtor = new (x: unknown) => x is string;
interface Bad { new (x: unknown): x is string }
declare function isArr(x: unknown): x is any[];
declare function isTexts(x: unknown): x is string[];
declare function isNamed(x: unknown): x is { name: string };
function check(texts: string[], items: any[], node: { name: any }): void {
    if (isArr(texts)) { let s: string[] = texts; } else { let z: never = texts; }
    if (isTexts(items)) { let s: string[] = items; } else { let z: never = items; }
    if (isNamed(node)) { let s: string = node.name; } else { let z: never = node; }
}
