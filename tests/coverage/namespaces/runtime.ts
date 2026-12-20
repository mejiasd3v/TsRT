const readBeforeDeclaration: number = NamespaceRuntime.double(1);

namespace NamespaceRuntime {
    const local = 1;
    export let counter: number = local;
    export const fixed = 1;
    export function double(input: number): number {
        return input * 2 + local;
    }

    export namespace Nested {
        export const first: number = local;
    }
}

namespace NamespaceRuntime {
    const local = "second";
    export const read: number = counter;

    export namespace Nested {
        export const second: string = local;
    }
}

namespace NamespaceRuntime.Dotted {
    export function identity<T>(input: T): T {
        return input;
    }
}

NamespaceRuntime.counter = 2;
const memberCall: number = NamespaceRuntime["double"](1);
const throughDottedNamespace: string = NamespaceRuntime.Dotted.identity("result");
const nestedFirst: number = NamespaceRuntime.Nested.first;
const nestedSecond: string = NamespaceRuntime.Nested.second;
