declare let left: bigint;
declare const right: bigint;
declare const count: number;
declare const input: unknown;
declare function keep<T extends bigint>(value: T): T;
type Numeric = bigint | number;
type BigOnly<T> = T extends bigint ? T : never;
const copied: bigint = keep(left);
const converted: Numeric = copied;
const extracted: BigOnly<Numeric> = left;
const sum: bigint = left + right;
const difference: bigint = right - left;
const masked: bigint = left & right;
const shifted: bigint = left << right;
const negative: bigint = -left;
const flipped: bigint = ~left;
const step: bigint = left++;
const text: string = "value " + right;
const ordered: boolean = left <= count;
const truthy: boolean = !left;
const empty: {} = left;
left += right;
left = right;
if (typeof input === "bigint") {
    const narrowed: bigint = input + right;
}
