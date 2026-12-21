declare function on(): boolean;
declare function noop(): void;
declare function record(x: number, self: (input: number) => void): void;
const fn = on() ? (x: number): void => record(x, fn) : noop;
const bad = on() ? (x: string): void => record(1, bad) : noop;
fn(3);
fn("wrong");
bad(3);
const countdown = (n: number): number => n < 1 ? 0 : countdown(n - 1);
const result: string = countdown(4);
const broken = (n: number): number => n < 1 ? "stop" : broken("oops");
function nested(a: boolean, b: boolean): number {
    return a ? b ? ("no") : 42 : false;
}
