namespace NamespaceRuntimeErrors {
    const privateValue = 1;
    export const fixed = 1;
    export let writable: number = 1;
    const earlyRead = later;
    export let later: number;

    export function result(input: number): string {
        return input;
    }
}

namespace NamespaceRuntimeErrors {
    export const leaked = privateValue;
    export const earlyAcrossBlocks = definedLater;
    export const definedLater = 1;
}

const hidden = NamespaceRuntimeErrors.privateValue;
NamespaceRuntimeErrors.fixed = 1;
NamespaceRuntimeErrors.writable = "bad";
const wrongNamespaceArgument = NamespaceRuntimeErrors.result("bad");

namespace NamespaceConflict {
    export const conflict = 1;
    const conflict = 2;
}
