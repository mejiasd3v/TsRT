type Root = Wrapper<Expression>;
interface Wrapper<T> { root: T; }
type Expression = Literal | Name;
type Link = Expression | Block;
interface Literal { kind: "str"; parent: Link; text: string; }
interface Name { kind: "id"; parent: Link; id: number; }
interface Block { kind: "block"; parent: Link; }

function ancestor(source: Root, node: Link) {
    while (node) {
        const name = node && source.root;
        const wrong: number = name;
        node = node.parent;
    }
}
