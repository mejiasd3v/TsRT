interface Point { x: number; y: number; }
type Points = Point[];
type Forward = Later[];
interface Later { a: number; b: string; }
const xs = [1];
const x = 1;
const y = "a";
const q = { x, y };
const p: Point = { x: 1, y: 2 };
const ps: Points = [p];
const z = ps[0].x + ps.length;
const nested: Forward = [{ a: 1, b: "ok" }];
const w = nested[0].a + nested.length + p.x;
