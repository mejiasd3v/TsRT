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

const erasedNamespace = (<any>NamespaceHidden).missing;
const looseCall: boolean = (NamespaceCalls as any).result(1);
const typedAgain: number = NamespaceCalls.result(1);
function shadowNamespace(NamespaceCalls: string) {
    const loose = (<any>NamespaceCalls).result(1);
    return NamespaceCalls.result(1);
}
