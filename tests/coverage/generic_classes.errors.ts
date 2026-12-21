class ValueBox<T extends string | number> {
    private value: T;
    readonly version = 1;
    constructor(value: T) { this.value = value; }
    get(): T { return this.value; }
}
class TextBox extends ValueBox<string> {}
class InvalidBox extends ValueBox<boolean> {}
class MissingArg extends ValueBox {}
class OtherBox {
    private value = 0;
    readonly version = 1;
    get(): number { return this.value; }
}
const bad = new ValueBox<boolean>(true);
const invalid: ValueBox<string> = new ValueBox(1);
const unrelated: ValueBox<number> = new OtherBox();
const imitated: ValueBox<number> = { value: 1, version: 1, get: (): number => 0 };
new TextBox(1);
new TextBox("key").version = 1;
const key = new TextBox("key").value;
const privateKey: keyof ValueBox<number> = "value";
const tuple = [false, 1] as [string, number];
