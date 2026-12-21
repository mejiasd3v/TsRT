namespace Syntax {
    export type Node = Literal | Name;
    interface BaseNode {
        checker?: TypeChecker;
        pos: number;
    }
    interface Literal extends BaseNode {
        kind: "literal";
        value: number;
    }
    interface Name extends BaseNode {
        kind: "name";
        identifier: string;
    }
    interface TypeChecker {
        getTypeOfSymbolAtLocation(node: Node): Node;
        same<Node>(node: Node): Node;
    }
    interface Wrapper<T> {
        value: T;
    }
    export interface Source {
        entry: Wrapper<Node>;
    }
}

function inspect(source: Syntax.Source): string {
    const node = source.entry.value;
    if (node.checker) {
        const result = node.checker.getTypeOfSymbolAtLocation({ kind: "name", identifier: "id", pos: 0 });
        const confirm: string = node.checker.same("independent");
        if (result.kind === "name") {
            return result.identifier + confirm;
        }
    }
    return "";
}
