interface Bits { mask: number; }
interface Box { value: Bits | string; }
declare function isBits(value: unknown): value is Bits;
declare function ready(): boolean;
declare const input: Bits | string;
declare const box: Box;
const selected: false | number = isBits(input) && (input.mask & 8);
const required: number = isBits(input) && (input.mask & 4);
if (isBits(input) && (input.mask & 2)) {
    const mask: number = input.mask;
    const wrong: string = input;
}
const independent: string = ready() && (42 & 1);
if (isBits((<Box>box).value)) {
    const a: Bits = (<Box>box).value;
    const b: Bits = box.value;
}
if (isBits((box as Box)["value"])) {
    const c: Bits = (box as Box).value;
}
if (isBits(box.value)) {
    const n: number = box.value.mask;
}

declare function absent(): undefined;
declare function present(): 1 | 2;
type NonNullValue = {};
declare function nonNull(): NonNullValue;
declare function key(): symbol;
declare const flags: number;
const guarded: false | number = !ready() && (flags & 4);
const missingFalse: number = !(ready()) && (42 & 4);
const always: number = !absent() && (42 & 4);
const skipped: false = !present() && (42 & 4);
const ambiguous: false = !nonNull();
const symbolFalse: false = !key();
let missing = !present();
missing = true;
let shortCircuit = !present() && (flags & 4);
shortCircuit = true;
declare const maybe: Bits | undefined;
if (!present() && maybe) {
    const mask: number = maybe.mask;
}
