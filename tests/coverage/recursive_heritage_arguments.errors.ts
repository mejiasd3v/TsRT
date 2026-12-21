namespace Syntax {
    export type Root = Wrapper<AttributeLike>;
    interface Wrapper<T> {
        entry: T;
    }
    type AttributeLike = Attribute | Spread;
    interface Element {
        pos: number;
    }
    interface Sequence<T extends Element> {
        readonly [index: number]: T;
        readonly length: number;
    }
    interface NamedElement extends Element {
        kind: "attribute";
    }
    interface AttributesBase<T extends NamedElement> {
        properties: Sequence<T>;
    }
    interface Attributes extends AttributesBase<AttributeLike> {}
    interface Attribute extends Element {
        kind: "attribute";
        name: string;
        parent?: Attributes;
    }
    interface Spread extends Element {
        kind: "spread";
        size: number;
        parent?: Attributes;
    }
}
function inspect(source: Syntax.Root): string {
    const entry = source.entry;
    if (entry.parent) {
        entry.parent.properties[0] = entry;
        entry.parent.properties.length = 0;
        const child = entry.parent.properties[0];
        if (child.kind === "attribute") {
            return child.size;
        }
    }
    return "";
}
