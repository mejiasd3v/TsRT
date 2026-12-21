interface Packet<T extends string | number = string, U extends T = T> {
    value: T;
    pick(value: T): T;
    call(value: T): number;
    same: U;
}
interface Packet<T extends number | string = string, U extends T = T> {
    second: U;
    pick(value: U[]): U;
    call(value: T): string;
    identity<T>(value: T): T;
    same: U;
}
declare const packet: Packet;
declare const numberPacket: Packet<number, 1>;
const primary: string = packet.pick("first");
const merged: string = packet.pick(["second"]);
const ordered: string = packet.call("later");
const fresh: number = packet.identity(2);
const second: 1 = numberPacket.second;
const exact: 1 = numberPacket.pick([1]);
const same: 1 = numberPacket.same;
