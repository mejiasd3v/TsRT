declare namespace NamespaceLibrary {
    interface Item<T> {
        value: T;
    }

    function identity<T>(value: T): T;
    const version: number;

    namespace Nested {
        function parse(value: string): number;
    }
}

namespace NamespaceTypes {
    type Label = string;
    export interface Summary {
        label: Label;
    }
}

namespace NamespaceTypes {
    type Label = number;
    export interface Summary {
        count: Label;
    }
}

interface NamespaceChild extends NamespaceTypes.Summary {
    enabled: boolean;
}

const namespaceResult: NamespaceLibrary.Item<number> = {
    value: NamespaceLibrary.identity(NamespaceLibrary.Nested.parse("123")),
};
const namespaceVersion: number = NamespaceLibrary.version;
const namespaceSummary: NamespaceChild = { label: "items", count: 1, enabled: true };

const looseVersion: string = (<any>NamespaceLibrary).version;
const untyped: number = (NamespaceLibrary as any).unknown;
