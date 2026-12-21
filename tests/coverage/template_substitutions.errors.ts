declare const interpolationSymbol: symbol;
declare const alternativeSymbol: string | symbol;
const disallowed = `value=${interpolationSymbol}`;
const possiblyDisallowed = `value=${alternativeSymbol}`;
function formatOne(value: number): string { return `value=${value}`; }
const wrongInterpolation = `outer=${formatOne("wrong")}`;
declare const interpolationNumber: number;
const wrongResult: number = `number=${interpolationNumber}`;
const wrongLiteral: "pending" = `ready`;
const major = "2.8";
const release = `${major}.0`;
const copy = release;
const exact: "2.8.0" = copy;
const version: "ver2.8.0-dev" = `ver${release}-${"dev"}`;
const typo: typeof release = "3.0";
function accept(x: "2.8.0"): void {}
accept(release);
accept(`${major}.1`);
let mutable = `${major}.0`;
mutable = "develop";
const mismatch: "2.8.0" = mutable;
function suffix(input: "a") {
    const text = `${input}b`;
    const wide: typeof text = "other";
    const wrong: "ab" = text;
    const contextual: "ab" = `${input}b`;
}
