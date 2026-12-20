interface Named {
    name: string;
}
interface Handler {
    (this: Named, count: number, ...parts: string[]): string;
}
interface Widget {
    name: string;
    action: Handler;
    invoke(this: Named, count?: number): string;
}
declare const widget: Widget;
const base: string = widget.action(2);
const rest: string = widget.action(2, "one", "two");
const keyed: string = widget["action"](2);
const optional: string = widget.invoke();
const optionalGiven: string = widget.invoke(3);
const free: (this: void, value: string) => string = (value: string): string => value;
const value: string = free("free");
const functionContext: { run: (this: Named, value: string) => string; name: string } = {
    name: "method",
    run: free,
};
const fromExpression: string = functionContext.run("valid");

interface Function {
    apply(this: Function, thisArg: any, argArray?: any): any;
    call(this: Function, thisArg: any, ...argArray: any[]): any;
}
declare const fn: Function;
const ordinary: string = fn.apply(undefined);
const applied: number = fn.apply(undefined, [1]);
const called: boolean = fn.call(undefined, 1, 2);

interface LocalSlot<T> {
    id: T;
    read(this: { id: T }, value: T): T;
}
declare const slot: LocalSlot<number>;
const specialized: number = slot.read(3);
