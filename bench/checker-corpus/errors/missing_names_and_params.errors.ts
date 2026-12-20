const x = unknownGlobal + 1;
const y = unknownFn(1);
function badRef(n: number): number { return missingVar; }
function noAnnot(p) { return p; }
const notFn = 42;
notFn();
