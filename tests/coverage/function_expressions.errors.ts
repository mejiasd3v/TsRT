const implicit = function (parameter) { return parameter; };
const implicitArrow = missingType => missingType;
const applyString = (text: string): string => text;
applyString(1);
applyString();
applyString("good", "extra");
const badArrowReturn = (arg: string): number => arg;
const badBlockReturn = function (): number { return "incorrect"; };
const callbackResult: (n: number) => string = n => n;
function callNumeric(callback: (value: number) => string) { return callback(1); }
callNumeric(value => value);
const violation = (x: number) => {
    let local: number = x;
    local = "not a number";
    return local;
};
const hidden = function privateName() { return 1; };
privateName();
const firstNamed = function sameName(sameName: string) { return sameName; };
const wrongNamed: number = firstNamed("shadow");
declare function pairCallback(f: (n: number) => number, seed: number): number;
pairCallback(n => n);
declare function inferredMap<T, U>(input: T, f: (item: T) => U): U;
const badInference: number = inferredMap(3, item => item.toString());
