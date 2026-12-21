interface Token<K extends string> extends NodeLike {
    kind: K;
}
interface NodeLike {
    parameter: NodeParameter;
}
interface NodeParameter {
    optional?: OptionalToken;
    spread: SpreadToken;
}
type OptionalToken = Token<"question">;
type SpreadToken = Token<"dots">;
declare const parameter: NodeParameter;
const kind: "question" = parameter.spread.kind;
const shape: SpreadToken = parameter.optional!;
const invalidIndex: SpreadToken["absent"] = 1;
const invalidKey: keyof SpreadToken = "absent";
interface Unsound extends SpreadToken {
    kind: "question";
}
