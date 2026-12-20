function calcNum(a: number, b: number) { return (a + b) * 3 - a / 2 + b % 5; }
function calcStr(tag: string, n: number) { return tag + "=" + n; }
function calcBool(x: number, y: number) { return (x < y) === (y >= 1); }
function flip(flag: boolean) { return !flag; }
const outNum: number = calcNum(8, 4);
const outStr: string = calcStr("val", outNum);
const outBool: boolean = calcBool(outNum, 10);
const outFlip: boolean = flip(outBool);
let infFromFn = calcNum(1, 2);
var infStrFromFn = calcStr("k", infFromFn);
const infBoolFromFn = flip(calcBool(infFromFn, 99));
