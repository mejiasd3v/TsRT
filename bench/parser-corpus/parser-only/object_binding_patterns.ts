type Context = { start: number; stop: number; nested: { error: string }; list: [number, number, number] };
declare const context: Context;
const {
    start,
    stop: end,
    nested: { error = "" },
} = context;
const { list: [first, , last, ...tail] } = context;
const { start: begun = 0, ...rest } = context;
const { "one": one, 2: two, default: fallback } = { 2: 2, one: 1, default: 0 };
function get({ start, nested: { error } }: Context = context): number {
    return start + error.length;
}
const { /* first */ start: result /* tail */, stop: other } = context;
const {nested: deeper,} = context;
