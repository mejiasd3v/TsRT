interface Entry { kind: string; parent?: Entry; }
interface Leaf extends Entry { kind: "leaf"; }
function first(value: string): string;
function first(value: number): number;
function first(value: string | number) { return value; }

export function findAncestor<T extends Entry>(node: Entry, callback: (element: Entry) => element is T): T | undefined;
export function findAncestor(node: Entry, callback: (element: Entry) => boolean | "quit"): Entry | undefined;
export function findAncestor(node: Entry, callback: (element: Entry) => boolean | "quit"): Entry | undefined {
    while (node) {
        const result = callback(node);
        if (result === "quit") return undefined;
        if (result) return node;
        if (!node.parent) return undefined;
        node = node.parent;
    }
    return undefined;
}

declare function ambient(value: string): string;
const one = first(1);
