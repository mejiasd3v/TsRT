namespace Flow {
    export type FlowNode = Start | Branch;
    interface Base {
        antecedent?: FlowNode;
        flags: number;
    }
    interface Start extends Base {
        kind: "start";
        value: number;
    }
    interface Branch extends Base {
        kind: "branch";
        target: string;
    }
    interface Box<T> {
        box: T;
    }
    export interface Container {
        entry: Box<FlowNode>;
    }
}

function inspectFlow(container: Flow.Container): number {
    const node = container.entry.box;
    const previous = node.antecedent;
    if (previous) {
        return previous.flags;
    }
    return node.flags;
}
namespace Syntax {
    export type Node = Literal | Name;
    interface Base {
        parent?: Node;
        pos: number;
    }
    interface Literal extends Base {
        kind: "literal";
        value: number;
    }
    interface Name extends Base {
        kind: "name";
        identifier: string;
    }
    interface Box<T> {
        box: T;
    }
    export interface Source {
        entry: Box<Node>;
    }
}

function inspectNode(source: Syntax.Source): string {
    const parent = source.entry.box.parent;
    if (parent) {
        if (parent.kind === "name") {
            return parent.identifier;
        }
    }
    return "";
}
