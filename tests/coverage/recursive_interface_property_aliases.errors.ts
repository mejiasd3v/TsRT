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

function rejectDeep(node: Shapes.Node): "abstract" {
    if (node.modifiers) {
        const child = node.modifiers[0];
        if (child.modifiers) {
            const wrong: "abstract" = child.modifiers[0].kind;
            child.modifiers[0] = child;
            child.modifiers.length = 0;
            return wrong;
        }
    }
    return "abstract";
}

function rejected(input: Shapes.Sequence<Shapes.Token<"outside">>): Shapes.Modifiers {
    return input;
}

function unmetConstraint(input: Shapes.Sequence<{ kind: number }>): number {
    return input.length;
}
