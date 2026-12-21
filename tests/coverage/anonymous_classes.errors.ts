interface ValueStorage<T> {
    get(): T;
    put(value: T): this;
}
declare function zero<T>(): T;
function makeBox(): { new <T>(): ValueStorage<T> } {
    return class<T> implements ValueStorage<T> {
        private value = zero<T>();
        get() { return this.value; }
        put(value: T): this { this.value = value; return this; }
    };
}
const Factory = makeBox();
const result: string = new Factory<number>().put(10).get();
new Factory<number>().put("x");
const fails = class implements ValueStorage<number> {
    get() { return false; }
    put(value: number): this { return this; }
};
