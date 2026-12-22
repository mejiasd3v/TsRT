declare enum Tag { Name, Text }
type ExpressionNode = NameNode | TextNode;
interface NameNode { kind: Tag.Name; child: ExpressionNode; }
interface TextNode { kind: Tag.Text; value: string; }
type TextOnly = ExpressionNode & { kind: Tag.Text };
declare const textNode: TextOnly;
declare const other: NameNode;
const invalid: TextOnly = other;
const missing = textNode.child;
const badValue: number = textNode.value;
declare const impossible: NameNode & TextNode;
const badKind = impossible.kind;

type Chain = { readonly value: number } & { next?: Chain };
const pair: Chain = { value: 1, next: { value: "bad" } };
function mutate(current: Chain): void {
    if (current.next) {
        current.next.value = 2;
    }
}

type Tree = { kind: "leaf"; text: string } | { kind: "pair"; left: Tree; right: Tree };
type PairNode = { kind: "pair" } & Tree;
declare const branch: PairNode;
const wrong: number = branch.left;
const unknownText = branch.left.text;

type Root = Box<Start>;
interface Box<T> { entry: T; }
interface Start { link: Derived; payload?: Payload; }
interface Derived extends Start {}
interface Invalid extends Derived { payload: string; }
type Payload = Leaf | Branch;
interface Leaf { kind: "leaf"; value: number; derived: Invalid; }
interface Branch { kind: "branch"; next: Payload; }

const badTree: Tree = { kind: "pair", left: { kind: "leaf", text: 9 }, right: branch };
const excess: Tree & { active: boolean } = { kind: "leaf", active: true, text: "ok", left: branch };

interface Origin { parent: Origin; mark: number; }
type Tagged = Item & { name: string };
interface Item { parent: Tagged; id: number; }
declare const item: Origin & Item;
const parentName: string = item.parent.name;
const ancestorMark: number = item.parent.parent.mark;
const wrongId: string = item.parent.id;
const badParent = item.parent.none;

interface Red { parent: Red | null; red: string; }
interface Blue { parent: Blue | null; blue: number; }
declare const blend: Red & Blue;
const nested: string = blend.parent.parent.red;
const mixed: string = blend.parent["parent"].red;
const label = (blend).parent.parent + "";
declare function acceptNumber(n: number): void;
acceptNumber(blend.parent.parent.red);
let unassigned: Red | null;
acceptNumber(unassigned.red);
if (blend.parent) {
    const both: Red & Blue = blend.parent;
    const wrongBlue: string = blend.parent.blue;
}

type Unreachable = { tag?: "x" | "y" } & { tag: number };
declare const clash: Unreachable;
const bottom: never = clash;
const missingTag = clash.tag;
