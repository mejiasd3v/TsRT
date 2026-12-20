// detached header

// attached to interface
interface A {
    // inside interface
    x: number;
} // trailing interface
// attached to alias
type B = A[]; /* trailing alias */
/* kept before const */
const a /* c1 */ : /* c2 */ { x: number } /* c3 */ = /* c4 */ { x: 1, };
const b /* c1 */ : /* c2 */ number[] /* c3 */ = /* c4 */ [1,];
const emptyObj: {} = {};
const emptyArr: number[] = [];
const multiObj = {
    // prop x
    x: 1, // trailing x
    y: /* init */ 2,
};
const multiArr = [
    // first
    1,
    2,
];
const elem = multiArr[ /* i */ 0 /* j */ ] + multiObj.x;
const c = a.x + b[0] + emptyArr.length + elem;
