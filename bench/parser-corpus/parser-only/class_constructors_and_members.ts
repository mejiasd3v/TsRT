interface Named { label(): string }
interface Flag { mark: string }
class Base<T> {
    value!: T;
    constructor(value: T) { this.value = value; }
}
export class OperationCanceledException { }
export class Derived<T> extends Base<T> implements Named, Flag {
    public readonly mark = "tag";
    private data?: T;
    protected value2: T;
    public static counter = 0;
    constructor(value: T) {
        super(value);
        this.value2 = value;
    }
    get current(): T { return this.value; }
    set current(value: T) { this.value = value; }
    public label(): string { return this.mark; }
    public reset() { delete this.data; }
    static make(value: number) { return new Derived<number>(value); }
}
const a = new Derived(1).label();
const b = new Derived<number>(2);
class Empty<T = number> {}
const c = new Empty<number>;
const nested = class<T> implements Named {
    constructor(publicValue: T) { this.value = publicValue; }
    value: T;
    label() { return "other"; }
};
