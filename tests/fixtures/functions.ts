function add(x: number, y: number): number { return x + y; }
function format(name: string, value: number) { return name + value; }
function ready(flag: boolean): boolean { return flag; }
const output: string = format("sum=", add(2, 3));
let valid = ready(add(1, 2) >= 3);
