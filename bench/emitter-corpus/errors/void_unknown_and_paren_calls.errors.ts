let vBad: void = undefined;
let vNot: boolean = !vBad;
function fVoid(): void { return 1; }
let vNotCall: boolean = !fVoid();
let uBad: unknown = 1;
let uToNum: number = uBad;
uBad();
(uBad)();
const notFn: number = 1;
(notFn)();
function oneArg(a: number): number { return a; }
(oneArg)();
(oneArg)(1, 2);
(oneArg)("s");
(missingFn)();
const ie1: number = Error.isError();
const ie2: boolean = (Error.isError)();
function recParen(x: number) { return (recParen)(x); }
