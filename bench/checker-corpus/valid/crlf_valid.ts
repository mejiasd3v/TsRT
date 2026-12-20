// CRLF valid script
const crlfA: number = 10 + 5;
function crlfFn(p: number, s: string): string { return s + p; }
let crlfOut = crlfFn(crlfA * 2, "ok=");
const crlfFlag = crlfA >= 15;
