function same(a: number, a: number): number { return a; }
function untyped(p, p) { return p; }
function mixed(x: number, x: string): string { return x; }
const r = mixed(1, 2);
function triple(a: number, a: number, a: number): number { return a; }
