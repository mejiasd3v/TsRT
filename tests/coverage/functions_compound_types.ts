interface Point {
    x: number;
    y: number;
}
type Points = Point[];
function sum(ps: Points): number {
    return ps[0].x + ps.length;
}
function make(
    x: number,
    y: number,
): Point {
    return { x, y };
}
function inlineObj(p: { x: number; y: number }): { x: number; y: number } {
    return p;
}
function first(a: number[]): number { return a[0]; }
function wrap(a: { p: Point }[]): Point[] {
    return [a[0].p];
}
const total = sum([make(1, 2), inlineObj({ x: 3, y: 4 })]) + first([5]) + wrap([{ p: { x: 6, y: 7 } }])[0].x;
