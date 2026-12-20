function noop(): void {
    return;
}
function retUndef(): void {
    return undefined;
}
function acceptUnknown(x: unknown): boolean {
    return Error.isError(x);
}
function idNum(x: number): number {
    return x;
}
function recWhole(x: number) {
    return (recWhole(x));
}
let vVoid: void = undefined;
let uVal: unknown = 1;
let aVal: any = vVoid;
const cParen1: number = (idNum)(1 + 2);
const cParen2: number = ((idNum))(3);
const cErr1: boolean = (Error.isError)(uVal);
const cErr2: boolean = ((Error.isError))(aVal);
const cNever: number = recWhole(1);
noop();
retUndef();
acceptUnknown(cParen1 + cParen2 + cNever);
