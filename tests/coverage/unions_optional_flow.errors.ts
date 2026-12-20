interface Opt {
    value?: number;
    id: string;
}

const missing: Opt = {};
const invalid: Opt = { id: "a", value: false };
const excess: Opt = { id: "a", other: 1 };
const wrongUnion: string | number | null = false;
const wrongArray: (number | string)[] = [1, false];

function requireValue(o: Opt): { id: string; value: number | undefined } {
    return o;
}

function check(x: string | number | undefined, o: Opt | null): number {
    const read = o.value;
    if (typeof x === "string") {
        const wrong: number = x;
        {
            const x = 1;
            const wrongShadow: string = x;
        }
    }
    const unsafe: number = x;
    return unsafe;
}

function selected(x: { kind: "a"; a: number } | { kind: "b"; b: number }): number {
    const missing = x.a;
    if (x.kind !== "a") return x.a;
    return x.a;
}

function absent(o: Opt): number {
    return o.value;
}

function noFinalReturn(x: string | undefined): string {
    if (x !== undefined) return x;
}
