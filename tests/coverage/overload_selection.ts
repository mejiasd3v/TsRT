interface Wrapper<T> {
    new (tag: "fixed"): { tag: T };
    new (tag: T): { tag: T; value: T };
    (tag: "fixed"): boolean;
    (tag: T): T;
}
declare const overloaded: Wrapper<number>;
const fixed: boolean = overloaded("fixed");
const value: number = overloaded(4);
const first: number = new overloaded("fixed").tag;
const second: number = new overloaded(4).value;
