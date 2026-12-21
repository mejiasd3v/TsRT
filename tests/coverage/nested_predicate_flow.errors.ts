interface Entry { value: number | string; name?: string; }
interface Box { inner: Entry; other: Entry; }
declare function isNumber(x: unknown): x is number;
declare function isText(x: unknown): x is string;
declare const replacement: Box;
function read(box: Box) {
    if (isNumber(box.inner.value)) {
        const n: number = box["inner"]["value"];
        const sibling: number = box.other.value;
        box.inner = replacement.inner;
        const stale: number = box.inner.value;
    } else {
        const s: string = box.inner.value;
        box.inner.value = 1;
        const n: number = box.inner.value;
        const stale: string = box.inner.value;
    }
    if (isText(box.inner.name)) {
        delete box.inner.name;
        const gone: undefined = box.inner.name;
        const old: string = box.inner.name;
    }
}
interface Link { parent: Link; value: string | number; }
function iterate(node: Link, list: Link[]) {
    if (isNumber(node.parent.value)) {
        for (node of list) {}
        const stale: number = node.parent.value;
    }
}
function walk(node: Link) {
    while (true) {
        node = node.parent;
        if (isNumber(node.parent.value)) {
            const keep: number = node.parent.value;
            return node;
        }
        node = node.parent;
        const stale: string = node.parent.value;
    }
}
function replace(this: Box, box: Box) {
    if (isNumber(box.inner.value)) {
        this.inner = box.inner;
    }
    while (true) {
        this.inner.value = box.inner.value;
        break;
    }
}
