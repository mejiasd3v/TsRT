let count = 2;
const positive = +<number>+count;
const negative = -<number>-count;
const nested = +(<number>+<number>+count);
const grouped = -(-count as number);
const split = +<number> /* between */ +count;
const opposite = +<number>-count;
const exponent = (-count as number) ** 2;
