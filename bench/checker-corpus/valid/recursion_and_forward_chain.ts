function recNever(n: number) { return recNever(n - 1); }
const neverVal = recNever(1);
const fwdChain = hopA(3);
function hopA(x: number) { return hopB(x + 1); }
function hopB(y: number) { return "v=" + (y * 2); }
