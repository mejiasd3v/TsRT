interface Names<T> { a: T; }
interface Names<U> { b: U; }
interface Arity<T> { a: T; }
interface Arity<T, U> { b: U; }
interface Bounds<T extends string> { a: T; }
interface Bounds<T extends number> { b: T; }
interface Defaults<T = string> { a: T; }
interface Defaults<T = number> { b: T; }
interface Packet<T extends string | number = string> { first: T; }
interface Packet<T extends number | string = string> { second: T; }
declare const packet: Packet;
packet.second = 3;
let wrongConstraint: Packet<boolean>;
