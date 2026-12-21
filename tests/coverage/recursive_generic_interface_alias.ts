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
type AlsoSpread = SpreadToken;
declare const parameter: NodeParameter;
const kind: "dots" = parameter.spread.kind;
const recursive: "dots" = parameter.spread.parameter.spread.kind;
const later: AlsoSpread = parameter.spread;
const indexed: AlsoSpread["kind"] = later.kind;
const key: keyof AlsoSpread = "kind";
interface Specialized extends SpreadToken {
    position: number;
}
declare const specialized: Specialized;
const extended: "dots" = specialized.kind;
