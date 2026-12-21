interface Leaf { kind: "leaf"; text: string; }
interface Branch { kind: "branch"; children: Tree[]; }
type Tree = Leaf | Branch;
declare function pick<T, S extends T>(items: T[], test: (item: T, index: number) => item is S): S;
declare function pick<T>(items: T[], test: (item: T, index: number) => boolean): T;
declare const trees: Tree[];
declare const names: string[];
const leaf = pick(trees, item => item.kind === "leaf");
const text: string = leaf.text;
const bad = leaf.children;
const branch: Branch = pick(trees, (item): item is Branch => item.kind === "branch");
const broad: Leaf = pick(trees, (item): boolean => item.kind === "leaf");
const found: string = pick(names, (item, index) => index < item.length);
const literal: "ok" = pick(names, item => (item === "ok"));
const wide: "ok" = pick(names, item => item !== "other");
const numberResult: number = pick(names, (item: unknown) => typeof item === "number");
const mismatch: string = pick(names, (item: number) => item > 0);
const body: number = pick(names, item => item.missing === 2);
const notBoolean: number = pick(names, item => item.length);
declare const codes: (1 | 2)[];
const exact: 1 | 2 = pick(codes, (code: number) => true);
const block: 1 = pick(codes, code => {
    const first: 1 | 2 = 1;
    if (code === 2) {}
    return code === first;
});
const multiple: 1 = pick(codes, code => { if (code === 2) return false; return code === 1; });
const reassigned: 1 = pick(codes, code => { function change() { code = 1; } return code === 1; });
const captured: 1 = pick(codes, code => { class C { change(): void { code = 2; } } return code === 1; });
const shadowed: 1 = pick(codes, code => { class C { change(code: number): void { code = 2; } } return code === 1; });
const fn: 2 = pick(codes, function (code) { return !(code === 1); });

interface Pair { left: Pair; right: Pair; }
declare const root: Pair;
declare function search<T, S extends T>(root: Pair, items: T[], test: (item: T) => item is S): S;
declare function search<T>(root: Pair, items: T[], test: (item: T) => boolean): T;
const wrong: string = search(root, codes, code => code === 2);
