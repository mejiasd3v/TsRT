// Valid exponentiation precedence, grouping, and right-associativity cases.
const a = (-x) ** 2;
const b = -(x ** 2);
const c = x ** -2;
const d = x ** - -2;
const e = x ** y ** z;
const f = x ** (-y) ** z;
const g = (-x) ** (-y) ** 2;
const h = 1 + (-x) ** 2;
const i = (+x) ** 2;
const j = (!x) ** 2;
const k = (~x) ** 2;
const l = x ** y * z;
const m = x * y ** z;
const n = (x ** -y) * z;
