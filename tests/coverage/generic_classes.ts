class ValueBox<T extends string | number = number> {
    private value: T;
    readonly version = 1;
    public count = 0;
    constructor(value: T) { this.value = value; }
    get(): T { return this.value; }
    result(): { value: T; done: false } | { value: never; done: true } {
        return { value: this.value, done: false };
    }
}
class TextBox extends ValueBox<string> {}
class InferredBox<U extends string | number> extends ValueBox<U> {}
const plain: ValueBox = new ValueBox(1);
const exact: ValueBox<string> = new TextBox("key");
const inferred: string = new InferredBox("value").get();
const version: 1 = exact.version;
const bracket: number = plain["value"];
plain.count++;
const pair: [string, number] = [exact.result().value, plain.get()] as [string, number];
const property: keyof ValueBox = "get";

class OptionalField {
    private note?: string;
    value = 0;
}
const ordinary = { value: 1 };
const optional: OptionalField = ordinary;
