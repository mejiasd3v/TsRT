// Forward call chain with explicit return annotations and trivia
const fwdStart: number = stepA(3);
const /* name trivia */ fwdText = describe(fwdStart, stepB(4, true));
function /* fn trivia */ stepA(/* p trivia */ n: number): number { return stepB(n + 1, n > 0); }
function stepB(v: number, ok: boolean,): number { return scale(v, 2); }
function scale(x: number, factor: number): number { return x * factor + 1; }
function describe(count: number, total: number): string { return "count=" + count + ",total=" + total; }
function tagFlag(ok: boolean) { return "ok=" + ok; }
const nested = stepA(stepB(2, !false,),);
const tagged = tagFlag(nested > 0);
