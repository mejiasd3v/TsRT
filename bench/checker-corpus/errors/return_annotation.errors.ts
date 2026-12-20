function retNum(x: number): number { return "no"; }
function retBool(s: string): boolean { return 1; }
function retStr(b: boolean): string { return b; }
function infNum(a: number) { return a + 1; }
const badRetUse: boolean = infNum(2);
