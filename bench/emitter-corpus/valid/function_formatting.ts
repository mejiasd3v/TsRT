function fnSingle(x: number, y: number): number { return x + y; }
function fnMulti(x: number, y: number): number {
    return x * y;
}
function fnMixedEnd(x: number): number { return x + 1;
}
function fnTrailing(
    a: number,
    b: string,
): string {
    return b + a;
}
const fRes: string = fnTrailing(fnSingle(2, 3) + fnMulti(4, 5) + fnMixedEnd(1), "v=");
