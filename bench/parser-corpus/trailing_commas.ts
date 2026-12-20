// Valid trailing commas in formal parameter lists and call expressions.
function one(a: number,): number {
    return a;
}
function two(a: number, b: string,): string {
    return b + a;
}
const r1 = one(1,);
const r2 = two(1, "x",);
const r3 = two(one(2,), "y",);
