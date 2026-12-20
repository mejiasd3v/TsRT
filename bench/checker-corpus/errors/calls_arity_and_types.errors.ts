const fwdBad = target("wrong");
const fwdArity = target(1, 2);
function target(n: number): number { return n + 1; }
function pair(a: string, b: boolean): string { return a + b; }
const p1 = pair("ok");
const p2 = pair(123, true);
const p3 = pair("ok", 1);
const p4 = pair("ok", true, false);
