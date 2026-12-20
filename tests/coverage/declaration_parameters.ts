interface Push<T> {
    push(...values: T[]): void;
}
interface FluentPush<T> extends Push<T> {
    append(...values: T[]): this;
}
interface NumberPush extends FluentPush<number> {
    label: string;
}
declare const buffer: NumberPush;
buffer.push();
buffer.push(1, 2, 3);
const label: string = buffer.append(1, 2).label;

interface Rows {
    add(...values: { id: number }[]): void;
}
declare const rows: Rows;
rows.add({ id: 1 }, { id: 2 });
declare const mapper: <T>(head: T, ...tail: T[]) => T;
const mapped: number = mapper(1, 2, 3);
const explicit: string = mapper<string>("head");
const pushNumbers: (...values: number[]) => void = buffer.push;
pushNumbers(1, 2);

function first<T>(head: T, ...tail: T[]): T {
    const rest: T = tail[0];
    return head;
}
const head: boolean = first(true, false, true);

const outside = "outer";
function defaults(count: number | undefined = 1, text = outside, copy = count) {
    const present: number = copy;
    count = undefined;
    var outside: number = 2;
    return text;
}
const text: string = defaults();
defaults(undefined, "inner", 3);

function beforeRequired(count = 0, label: string): string {
    return label;
}
beforeRequired(undefined, "ready");

function optional(count?: number, label?: string): number | undefined {
    return count;
}
const optionalCall: (count?: number, label?: string) => number | undefined = optional;
optionalCall();
optionalCall(undefined, "ready");
