namespace Tree {
    export interface BaseNode { pos: number; }
    export interface TextRange { end: number; }
    export interface ReadonlyArray<T> { readonly length: number; readonly [index: number]: T; }
    export type MutableNodeArray<T extends BaseNode> = NodeArray<T> & T[];
    export interface NodeArray<T extends BaseNode = BaseNode> extends ReadonlyArray<T>, TextRange {
        hasTrailingComma?: boolean;
    }
}
interface Leaf extends Tree.BaseNode { label: string; }
declare const children: Tree.MutableNodeArray<Leaf>;
const first: Leaf = children[0];
const label: string = children[0].label;
const end: number = children.end;
const count: number = children.length;
declare const declared: Tree.NodeArray;
const pos: number = declared[0].pos;
const ordinary: Leaf[] = children;

interface Shape { id: number; }
interface Tagged { label: string; }
interface Specialized<T extends Shape = Shape> extends Tagged { value: T; }
interface DefaultBase extends Specialized { active: boolean; }
interface NarrowId extends Shape { id: 1; }
interface Compatible extends Shape, NarrowId { id: 1; }
type Values<T extends Shape = Shape, U extends T = T> = { primary: T; extra: U; };
declare const values: Values;
const extra: number = values.extra.id;
function keep<T extends Shape>(value: T): T {
    const id: number = value.id;
    return value;
}
const kept: string = keep({ id: 1, title: "leaf" }).title;
declare function pair<T extends string = "default", U extends T = T>(first?: T, second?: U): U;
const preset: "default" = pair();
const changed: "changed" = pair<"changed">("changed");
const inferred: "one" = pair("one", "one");
interface Factory<R> { make<T extends R = R>(value?: T): T; }
declare const factory: Factory<Shape>;
const made: number = factory.make().id;
const precise: string = factory.make({ id: 1, title: "text" }).title;
declare const callback: <T extends number = 1>(value?: T) => T;
const fallback: 1 = callback();
const picked: 2 = callback<2>();

type Forward<T extends U, U = number> = T;
const forward: Forward<1> = 1;

interface Chain<T> { next: T; }
interface Link { next: Link; info: number; }
declare function follow<T extends Chain<T>>(value: T): T;
declare const link: Link;
const linked: number = follow(link).next.info;
