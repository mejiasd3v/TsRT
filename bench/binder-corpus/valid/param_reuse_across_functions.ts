function f1(x: number, y: string): string {
    return y + x;
}
function f2(x: number, y: string): number {
    return x + 1;
}
function f3(x: boolean, y: number): boolean {
    return x;
}
f1(1, "a");
f2(2, "b");
f3(true, 3);
