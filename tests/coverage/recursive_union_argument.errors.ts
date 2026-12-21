type Tree<T> = T | { left: Tree<T>, right: Tree<T> };
type Branch<U> = { left: Branch<U>, right: Branch<U> } | U;
const tree: Tree<number> = { left: { left: 1, right: 2 }, right: 3 };
const bad: Tree<number> = { left: { left: 1, right: "oops" }, right: 4 };
function walk(t: Tree<number>): number {
    return typeof t === "number" ? t : walk(t.left) + walk(t.right);
}
function get(t: Tree<string>): string {
    if (typeof t === "string") return t;
    const mismatch: Tree<number> = t.left;
    return typeof t.left === "string" ? t.left : get(t.left.right);
}
declare const other: Branch<boolean>;
const same: Tree<boolean> = other;
const wrong: Tree<number> = other;
const excess: Tree<{ a: number }> = { left: { a: 1, extra: 2 }, right: { a: 1 } };
