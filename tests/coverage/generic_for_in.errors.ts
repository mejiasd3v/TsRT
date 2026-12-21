function extend<T, U>(first: T, second: U): T & U {
    const result: T & U = <any>{};
    for (const id in second) {
        (result as any)[id] = (second as any)[id];
        const key: keyof U = id;
        const value: U[keyof U] = second[id];
        const wrong: number = id;
        const unrelated: keyof T = id;
    }
    for (const id in first) {
        (<any>result)[id] = (<any>first)[id];
    }
    return result;
}
const pair = extend({ name: "x" }, { count: 1 });
const wrong: string = pair.count;

function firstKey<T>(obj: T, key: keyof T) {
    for (const id in obj) {
        const str: string = id;
        const bad: typeof id = key;
        const value: T[typeof id] = obj[key];
        if (id === "x") {
            const literal: "x" = id;
        }
        return id;
    }
    return undefined;
}
const found = firstKey({ x: true, 123: "x" }, 123);
const good: "x" | undefined = found;
const badKey: 123 | undefined = found;

function firstValue<T>(obj: T) {
    for (const id in obj) return obj[id];
}
declare const codes: { [k: number]: string };
const badValue: undefined = firstValue(codes);
