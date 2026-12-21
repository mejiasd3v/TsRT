namespace Bindings {
    export type Root = Wrapper<BindingPattern>;
    interface Wrapper<T> {
        root: T;
    }
    type BindingPattern = ObjectPattern | ArrayPattern;
    type BindingName = Identifier | BindingPattern;
    interface Identifier {
        kind: "identifier";
        text: string;
    }
    interface ObjectPattern {
        kind: "object";
        name: BindingName;
    }
    interface ArrayPattern {
        kind: "array";
        name: BindingName;
    }
}

namespace Expressions {
    export type Root = Wrapper<Expression>;
    interface Wrapper<T> {
        root: T;
    }
    type Expression = Arrow | Identifier;
    interface Arrow {
        kind: "arrow";
        body: Block | Expression;
    }
    interface Identifier {
        kind: "identifier";
        text: string;
    }
    interface Block {
        kind: "block";
        body: string;
    }
}

function inspectBinding(source: Bindings.Root): string {
    const name = source.root.name;
    if (name.kind === "identifier") {
        return name.text;
    }
    return name.name.kind;
}

function inspectExpression(source: Expressions.Root): string {
    const root = source.root;
    if (root.kind === "arrow") {
        const body = root.body;
        if (body.kind === "arrow") {
            return body.body.kind;
        }
        if (body.kind === "identifier") {
            return body.missing;
        }
    }
    return "";
}
