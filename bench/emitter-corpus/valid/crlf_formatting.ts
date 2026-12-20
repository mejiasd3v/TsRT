// CRLF header
const cr_a: number = 10;
let cr_b: string = "hi";
function cr_single(x: number): number { return x + cr_a; }
function cr_multi(y: number): number {
    return cr_single(y) * 2;
}
var cr_out: string = cr_b + cr_multi(3);
