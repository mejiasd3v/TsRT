namespace Syntax {
    export type Root = Wrapper<Signature>;
    interface Wrapper<T> {
        node: T;
    }
    type Signature = Call | Accessor;
    type Accessor = Getter | Setter;
    export interface Base {
        kind: Signature["kind"];
    }
    interface Call extends Base {
        kind: "call";
    }
    interface Getter extends Base {
        kind: "get";
    }
    interface Setter extends Base {
        kind: "set";
    }
}
function inspect(source: Syntax.Root): "call" | "get" | "set" {
    return source.node.kind;
}
function make(kind: "call" | "get" | "set"): Syntax.Base {
    return { kind: "other" };
}
