type RecursiveRoot = RecursiveWrapper<RecursiveExpression>;
interface RecursiveWrapper<T> { root: T; }
type RecursiveExpression = RecursiveArrow | RecursiveName;
interface RecursiveArrow { kind: "arrow"; body: RecursiveBlock | RecursiveExpression; }
interface RecursiveName { kind: "name"; }
interface RecursiveBlock { kind: "block"; }

interface Token<K extends string> extends NodeLike {
    kind: K;
}
interface NodeLike {
    last: EndToken;
}
interface Documentation {
    text: string;
}
type EndToken = Token<"end"> & Documentation;
declare const end: EndToken;
const kind: "end" = end.kind;
const text: string = end.text;
const recursive: "end" = end.last.kind;

interface SharedToken<K extends string> extends SharedNode {
    kind: K;
}
interface SharedNode {
    union: SharedBases;
}
interface FirstBase {
    shared: FirstShape;
}
interface SecondBase {
    shared: SecondShape;
}
interface SharedBases extends FirstBase, SecondBase {}
interface SharedDoc { text: string; }
type FirstShape = SharedToken<"left"> & SharedDoc;
type SecondShape = SharedToken<"left"> & SharedDoc;
