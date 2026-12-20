interface Point { x: number; y: number; }
type Points = Point[];
const p: Point = { x: 1, y: 2 };
const ps: Points = [p];
const z = ps[0].x + ps.length;

interface Empty {}
type EmptyObj = {};
type Num = number;
type Alias = Num;
type Pair = {
    a: number
    b: string
};
type CommaPair = { a: number, b: string, };
type Matrix = number[][];
type InlineArr = { k: number; v: boolean }[][];
const inlineVal: { m: number; n: string } = { m: 1, n: "ok" };
