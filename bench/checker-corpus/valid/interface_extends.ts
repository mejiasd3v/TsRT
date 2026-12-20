interface Base {
  x: { a: number };
}
interface Mid extends Base {
  x: { a: number; b: number };
}
interface Leaf extends Mid {
  label: string;
}
const leaf: Leaf = { x: { a: 1, b: 2 }, label: "ok" };
const base: Base = leaf;
const sum = leaf.x.a + leaf.x.b + base.x.a;
