// Leading line comment
/* Leading block comment */
/* Multi-line
 * block comment
 * with stars ***
 */
let /* a */ x /* b */ : /* c */ number /* d */ = /* e */ 1 /* f */; // trailing
/**/const y: number = x + /* inline */ 2;
// Consecutive line 1
// Consecutive line 2
/* *a* */var z: string = "ok" + y;
function addC(/* p */ a: number, /* q */ b: number): number { /* body */ return a + /* mid */ b; }
const sumC: number = addC(x, y); // end
