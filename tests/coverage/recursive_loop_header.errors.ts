declare enum Kind { Name, Part, Foreign }
interface Link { kind: Kind; parent: Link; value: string | number; }
declare function isText(value: unknown): value is string;
declare function next(value: string): Link;

function isPart(node: Link): boolean {
    switch (node.kind) {
        case Kind.Name:
            while (node.parent.kind === Kind.Name) {
                node = node.parent;
            }
            const stale: Kind.Name = node.kind;
            return node.parent.kind === Kind.Part;
        default: return false;
    }
}

function walk(node: Link, other: Link) {
    if (isText(node.value)) {
        while (next(node.value)) node = next(node.value);
        const stale: string = node.value;
    }
    if (isText(other.value)) {
        while (node.kind === Kind.Name) node = node.parent;
        const unchanged: string = other.value;
    }
}
