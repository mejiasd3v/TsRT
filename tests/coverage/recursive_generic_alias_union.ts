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
const kind: "plus" | "minus" = operation.operator.kind;
const nextText: string = operation.operator.operation.operator.text;
const operator: BinaryOperator = operation.operator;
if (operator.kind === "plus") {
    const narrowed: "plus" = operator.kind;
}
