const te_n: number = 42;
let te_s: string = "erased";
var te_b: boolean = true;
const te_inf_n = te_n + 1;
let te_inf_s = te_s + te_inf_n;
var te_inf_b = !te_b;
function te_add(
    x: number,
    y: number,
): number {
    return x + y;
}
function te_fmt(label: string, val: number, ok: boolean): string { return label + val + ok; }
const te_out: string = te_fmt(
    te_inf_s,
    te_add(te_n, te_inf_n),
    te_inf_b,
);
