// File header comment for trivia pos tracking
/* Block header comment
 * spanning multiple lines.
 */
const cm_a: number /* type comment */ = 1 + /* mid expr */ 2; // trailing line comment
/* leading before var */ let cm_b: string = "ok" /* after lit */ + cm_a;
function cm_fn(/* p1 doc */ x: number, /* p2 doc */ y: number): number {
    // inside function before return
    return (x /* left */ + y) * 2; /* after return stmt */
}
/* before call */ const cm_c: number = cm_fn(10, 20);
// final comment before EOF without trailing newline