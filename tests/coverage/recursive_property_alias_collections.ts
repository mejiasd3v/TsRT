namespace Flow {
    export type TypeMapper = (t: TypeParameter) => Type;
    export interface Type {
        flags: number;
    }
    export interface Node {
        contextualMapper?: TypeMapper;
    }
    export interface TypeParameter extends Node {
        index: number;
    }
    interface Wrapper<T> {
        value: T;
    }
    export interface Source {
        mapper: Wrapper<TypeMapper>;
    }
}

function inspectMapping(source: Flow.Source, parameter: Flow.TypeParameter): number {
    const mapper = parameter.contextualMapper;
    if (mapper) {
        return mapper(parameter).flags;
    }
    return source.mapper.value(parameter).flags;
}

namespace Documentation {
    export type JSDocTag = UnknownTag | TemplateTag;
    interface BaseNode {
        jsDocCache?: TagList<JSDocTag>;
        pos: number;
    }
    interface UnknownTag extends BaseNode {
        kind: "unknown";
    }
    interface TemplateTag extends BaseNode {
        kind: "template";
        value: string;
    }
    interface TagList<T> {
        readonly [index: number]: T;
    }
    interface Wrapper<T> {
        value: T;
    }
    export interface Source {
        tag: Wrapper<JSDocTag>;
    }
}

function inspectTag(source: Documentation.Source): string {
    const tags = source.tag.value.jsDocCache;
    if (tags) {
        const first = tags[0];
        if (first.kind === "template") {
            return first.value;
        }
    }
    return "";
}

namespace Syntax {
    export type Node = Literal | Name;
    interface BaseNode {
        children?: Node[];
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
    interface Wrapper<T> {
        value: T;
    }
    export interface Source {
        entry: Wrapper<Node>;
    }
}

function inspectChildren(source: Syntax.Source): string {
    const node = source.entry.value;
    if (node.children) {
        const first = node.children[0];
        if (first.children) {
            const nested = first.children[0];
            if (nested.kind === "name") {
                return nested.identifier;
            }
        }
    }
    return "";
}
