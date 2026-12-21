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
const kind: "begin" = end.kind;
const text: number = end.text;
const nextText: boolean = end.last.text;
const invalidKey: keyof EndToken = "missing";
declare const incomplete: Token<"end">;
const missing: EndToken = incomplete;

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
type SecondShape = SharedToken<"right"> & SharedDoc;
