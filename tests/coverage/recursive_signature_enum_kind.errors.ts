declare enum SignatureKind {
    Call,
    Get,
    Set,
    Other
}
namespace Signatures {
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
        kind: SignatureKind.Call;
    }
    interface Getter extends Base {
        kind: SignatureKind.Get;
    }
    interface Setter extends Base {
        kind: SignatureKind.Set;
    }
}
function inspect(source: Signatures.Root): SignatureKind.Call | SignatureKind.Get | SignatureKind.Set {
    return source.node.kind;
}
function make(kind: SignatureKind.Call | SignatureKind.Get | SignatureKind.Set): Signatures.Base {
    return { kind: SignatureKind.Other };
}
