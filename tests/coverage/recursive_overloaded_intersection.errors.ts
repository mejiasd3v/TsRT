interface Left { value: number; next?: Left; }
interface Right { value: number; next?: Right; }
interface Items<T> {
    every<S extends T>(test: (item: T) => item is S): this is Items<S>;
    every(test: (item: T) => boolean): boolean;
}
interface Access { pos: number; items: Items<Left>; }
interface Named { name: string; items: Items<Right>; }
declare function isNamed(value: unknown): value is Named;
declare const node: Access;
if (isNamed(node)) {
    const ok: boolean = node.items.every(x => x.value > 0);
    const bad: string = node.items.every(x => x.value > 0);
    const invalid = node.items.every(x => x.next ? x.next.missing : false);
}
