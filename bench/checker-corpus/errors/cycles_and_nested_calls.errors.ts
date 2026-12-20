function cycA(x: number) { return cycB(x + 1); }
function cycB(y: number) { return cycA(y + 1); }
function inc(n: number): number { return n + 1; }
function strId(s: string): string { return s; }
function fmt(s: string, n: number) { return s + n; }
const nestedStop = fmt(inc("x"), "y");
const nestedContinue = fmt(strId(123), "y");
const arityOnly = fmt(123);
const arityWithNested = fmt(inc("x"));
