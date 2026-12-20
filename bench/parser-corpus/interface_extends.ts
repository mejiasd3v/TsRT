interface Base {
    x: { a: number };
}
interface Derived extends Base {
    x: { a: number; b: number };
}
interface Empty {}
interface EmptyDerived extends Empty {}
interface Pos {
    pos: { x: number; y: number };
}
interface Named /* c1 */ extends /* c2 */ Pos /* c3 */ {
    label: string;
}
interface Sub
    extends
    Named
{
    id: number;
}
const n: Named = { pos: { x: 1, y: 2 }, label: "origin" };
