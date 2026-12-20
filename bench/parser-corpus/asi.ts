const asi_a: number = 10
let asi_b: number = asi_a + 5
var asi_c: boolean = asi_b >= 15
function asi_double(n: number): number {
    return n * 2
}
function asi_inline(n: number): number { return n + 1 }
const asi_d: number = asi_double(asi_b)
const asi_e: string = "val=" + asi_d;
const asi_f: number = asi_inline(asi_d)
asi_double(asi_f)
asi_inline(asi_d)
