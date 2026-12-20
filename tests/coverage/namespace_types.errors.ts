namespace NamespaceHidden {
    interface Private {
        value: number;
    }

    export type Public = Private;
}

namespace NamespaceHidden {
    export type Bad = Private;
}

interface NamespacePublic extends NamespaceHidden.Public {
    ready: boolean;
}

let missingNamespace: NamespaceHidden.Private;
let wrongNamespace: DoesNotExist.Item;
let plainNamespace: NamespaceHidden;
const badNamespaceValue = NamespaceHidden;
const badNamespaceObject: NamespacePublic = { value: "bad", ready: true };

declare namespace NamespaceCalls {
    function result(value: number): string;
}

const wrongNamespaceParameter = NamespaceCalls.result("bad");
const wrongNamespaceReturn: number = NamespaceCalls.result(1);
