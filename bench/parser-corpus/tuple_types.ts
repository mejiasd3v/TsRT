type Empty = [];
type Payload = [number, [string, boolean], (number | null)[],];
type Packet<T> = [T, boolean];
type Payloads = Payload[];

function first(packet: Packet<number>): number {
    return packet[0];
}
function wrap<T>(value: T): [T, boolean] {
    return [value, true];
}
function identity<T>(value: T): T { return value; }

const empty: Empty = [];
const payload: Payload = [1, ["ready", false], [1, null]];
const copies: Payloads = [payload];
const nonempty = first(wrap(7));
const explicit = identity<[number, string]>([3, "three"]);
