type OnlyType = { a: number };
const q = { OnlyType, missing, later };
const later = 1;
const before = after;
const after = 2;
function fnForward(): number { return fnLater; }
const fnLater = 3;
const r: number = fnForward();
