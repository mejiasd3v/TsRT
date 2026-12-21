interface AncestorNode {
    parent: AncestorNode | undefined;
    kind: "node" | "function";
}
interface ProbeFunctionLike extends AncestorNode {
    kind: "function";
    name: string;
}
function findAncestor<T extends AncestorNode>(node: AncestorNode, callback: (element: AncestorNode) => element is T): T | undefined;
function findAncestor(node: AncestorNode, callback: (element: AncestorNode) => boolean | "quit"): AncestorNode | undefined;
function findAncestor(node: AncestorNode | undefined, callback: (element: AncestorNode) => boolean | "quit"): AncestorNode | undefined {
    while (node) {
        const result = callback(node);
        if (result === "quit") {
            return undefined;
        }
        else if (result) {
            return node;
        }
        node = node.parent;
    }
    return undefined;
}
function isProbeFunctionLike(node: AncestorNode): node is ProbeFunctionLike {
    return node.kind === "function";
}
function test(node: AncestorNode): ProbeFunctionLike | undefined {
    return findAncestor(node, isProbeFunctionLike);
}
declare const bound: AncestorNode;
let narrowed: ProbeFunctionLike | undefined = test(bound);
function callbackConsumers(node: AncestorNode): void {
    const named: ProbeFunctionLike | undefined = findAncestor(node, isProbeFunctionLike);
    const plain: AncestorNode | undefined = findAncestor(node, element => element.parent !== undefined);
    const quit: AncestorNode | undefined = findAncestor(node, element => element.parent === undefined ? "quit" : true);
    const arrow: ProbeFunctionLike | undefined = findAncestor(node, (element): element is ProbeFunctionLike => element.kind === "function");
}
