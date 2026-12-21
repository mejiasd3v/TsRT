interface Token<K extends string> extends NodeLike {
    kind: K;
    text: string;
}
interface NodeLike {
    operation: Operation;
}
interface Operation {
    operator: BinaryOperator;
}
type BinaryOperator = Token<"plus"> | Token<"minus">;
declare const operation: Operation;
const invalidKind: "asterisk" = operation.operator.kind;
const invalidProperty: string = operation.operator.missing;
const operator: BinaryOperator = operation.operator;
if (operator.kind === "plus") {
    const incorrect: "minus" = operator.kind;
}
