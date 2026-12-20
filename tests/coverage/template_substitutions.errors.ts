declare const interpolationSymbol: symbol;
declare const alternativeSymbol: string | symbol;
const disallowed = `value=${interpolationSymbol}`;
const possiblyDisallowed = `value=${alternativeSymbol}`;
function formatOne(value: number): string { return `value=${value}`; }
const wrongInterpolation = `outer=${formatOne("wrong")}`;
declare const interpolationNumber: number;
const wrongResult: number = `number=${interpolationNumber}`;
const wrongLiteral: "pending" = `ready`;
