interface Shape { id: number; }
type Box<T extends Shape> = { item: T; };
type Bad = Box<{ id: string }>;
type Incorrect<T extends number = string> = T;
type Own<T = T> = T;
type Later<T = U, U = number> = T;
type Reversed<A extends B,B extends A> = A;
type Order<T = number,U> = T;
type Ranged<T, U = T> = { item: U; };
type Missing = Ranged;
declare function constrained<T extends Shape>(input: T): T;
constrained({ id: "wrong" });
constrained<{ id: string }>({ id: "wrong" });
declare function literal<T extends "one" | "two">(input: T): T;
literal("wrong");
interface Factory<R> { make<T extends R = R>(value?: T): T; }
declare const factory: Factory<Shape>;
factory.make<string>("wrong");

interface Narrow extends Shape { id: 1; }
interface ReadonlyShape { readonly id: number; }
interface Incompatible extends Shape, Narrow {}
interface ReadonlyConflict extends Shape, ReadonlyShape {}
interface InvalidOverride extends Shape, Narrow { id: number; }
interface BadA extends BadB, Shape {}
interface BadB extends BadA {}
type Circular<T extends T & { key: number }> = T;
function write<T extends { [key: string]: number }>(value: T, key: string): void {
    value[key] = 1;
}
