interface Clock { now?(): number; }
declare const clock: Clock | undefined;
const read = typeof clock !== "undefined" && clock.now;
const wrong: () => number = read;
const test: false | undefined | (() => number) = read;
function sample(flag: boolean, get: () => number) {
    const callback = flag && get;
    if (callback) {
        const bad: string = callback();
        return callback();
    }
    return 0;
}
const value: number = sample(true, () => 1);
declare namespace Platform { const active: boolean; }
const key: "object" = typeof Platform;
declare namespace Types { interface Only {} }
const invalid = typeof Types;
const time: number = typeof clock !== "undefined" && clock.now ? clock.now() : 0;
function measure(source: Clock | undefined) {
    if (source && source.now) {
        const good: number = source.now();
        const bad: string = source.now();
    }
    if (source) {
        source.now();
    }
}
type Transform = (pos: number) => number;
declare const maybe: Transform | undefined;
const direct: Transform = maybe || (pos => pos);
const invalidResult: Transform = maybe || (pos => "x");
function install(target: { transform?: Transform }, transform?: Transform) {
    target.transform = transform || (pos => pos);
    const ok: number = target.transform(1);
    const bad: string = target.transform(1);
    target.transform = transform || (pos => false);
}
declare const path: string;
declare function exists(path: string): boolean;
const valueOrEmpty = path && !exists(path);
const emptyOrFlag: "" | boolean = valueOrEmpty;
const wrongFlag: boolean = valueOrEmpty;
const lengthOrEmpty: "" | number = path && path.length;
const different: (s: string) => string | number = maybe || (s => s.toUpperCase());
declare function useText(fn: (s: string) => unknown): void;
useText(maybe || (s => s.length));
if (valueOrEmpty) {
    const positive: true = valueOrEmpty;
} else {
    const negative: false | "" = valueOrEmpty;
}
const size = path && path.length;
if (size) {
    const narrowed: number = size;
    const bad: string = size;
}
