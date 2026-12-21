declare enum Tag { Name, Text }
type ExpressionNode = NameNode | TextNode;
interface NameNode { kind: Tag.Name; child: ExpressionNode; }
interface TextNode { kind: Tag.Text; value: string; }
type TextOnly = ExpressionNode & { kind: Tag.Text };
declare const textNode: TextOnly;
const content: string = textNode.value;
declare const impossible: NameNode & TextNode;
const empty: never = impossible;
interface Container { item: ExpressionNode; }
declare const narrowed: Container & { item: TextNode };
const nameText: string = narrowed.item.value;

type Chain = { readonly value: number } & { next?: Chain };
const pair: Chain = { value: 1, next: { value: 2 } };
function nextValue(current: Chain): number {
    if (current.next) {
        return current.next.value;
    }
    return current.value;
}

type Tree = { kind: "leaf"; text: string } | { kind: "pair"; left: Tree; right: Tree };
type PairNode = { kind: "pair" } & Tree;
declare const branch: PairNode;
const child: Tree = branch.left;
const asserted = { left: { kind: "leaf" } } as { left: Tree };
function read(tree: Tree): string {
    if (tree.kind === "leaf") {
        return tree.text;
    }
    return read(tree.right);
}

type Root = Box<Start>;
interface Box<T> { entry: T; }
interface Start { link: Derived; payload?: Payload; }
interface Other { payload?: Payload; }
interface Derived extends Start, Other {}
type Payload = Leaf | Branch;
interface Leaf { kind: "leaf"; value: number; }
interface Branch { kind: "branch"; next: Payload; }
declare const root: Root;
const result: Payload | undefined = root.entry.link.link.payload;

type ActiveTree = Tree & { active: boolean };
const selected: ActiveTree = { kind: "pair", active: true, left: { kind: "leaf", text: "ok" }, right: child };
type Group = { kind: "entry"; name: string } | { kind: "group"; children: Group[] };
const group: Group = { kind: "group", children: [{ kind: "entry", name: "ok" }] };

declare enum AliasTag { First = 1, Second = 1 }
declare const both: { tag: AliasTag.First } & { tag: AliasTag.Second };
const duplicateTag: AliasTag.Second = both.tag;
