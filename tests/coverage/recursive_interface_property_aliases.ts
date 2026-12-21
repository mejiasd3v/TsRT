namespace Shapes {
    export type Modifiers = Sequence<Modifier>;
    export type Modifier = Token<"abstract"> | Token<"declare">;
    export interface Sequence<T extends Node> {
        readonly length: number;
        readonly [index: number]: T;
    }
    export interface Node {
        kind: string;
        modifiers?: Modifiers;
    }
    export interface Token<K extends string> extends Node {
        kind: K;
    }
}

function readDeep(node: Shapes.Node): "abstract" | "declare" {
    if (node.modifiers) {
        const child = node.modifiers[0];
        if (child.modifiers) {
            return child.modifiers[0].kind;
        }
    }
    return "abstract";
}

function accepted(input: Shapes.Sequence<Shapes.Token<"declare">>): Shapes.Modifiers {
    return input;
}
