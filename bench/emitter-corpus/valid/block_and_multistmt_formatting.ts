function fbEmpty() { }
function fbMultiStmt(a: number): number {
    let b: number = a + 1;
    const c: number = b * 2;
    return c;
}
{ let sbX: number = 1; const sbY: number = sbX + 2; }
{
    let mbX: number = 10;
    const mbY: number = mbX + 20;
}
{ }
const fbOut: number = fbMultiStmt(3);
