class Counter {
    readonly label: string = "counter";
    value: number = 0;
    optional?: number;

    constructor(start: number, offset?: number) {
        this.value = start;
        if (offset !== undefined) this.value += offset;
    }

    increment(by: number): number {
        this.value += by;
        return this.value;
    }

    echo<T>(value: T): T {
        return value;
    }
}
class DerivedCounter extends Counter {
    read(): number {
        return this.value;
    }
}
const counter: Counter = new DerivedCounter(3);
const account = new Counter(4, 1);
const copy: Counter = {label: "copy", value: 3, increment: account.increment, echo: account.echo};
const next: number = counter.increment(2);
const greeting: string = account.echo<string>("hi");
const Constructor = DerivedCounter;
const result: number = new Constructor(13).read();
class Empty {}
const empty: Empty = new Empty;
function build(start: number): number {
    class Local {
        value: number = 1;
        getValue(bonus: number): number {
            const result = bonus + start;
            return this.value + result;
        }
    }
    return new Local().getValue(5);
}
