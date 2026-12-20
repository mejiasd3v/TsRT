interface Named {
    name: string;
}
interface Handler {
    (this: Named, count: number, ...parts: string[]): string;
}
interface Widget {
    name: string;
    action: Handler;
    invoke(this: Named, value: string): number;
}
declare const widget: Widget;
declare const wrong: { name: number; action: Handler };
const detached = widget.action;
const withoutReceiver = detached(1);
const wrongReceiver = wrong.action(1);
const wrongIndexReceiver = wrong["action"](1);
const wrongArgument = widget.action("one");
const wrongArity = widget.action();
const wrongRest = widget.action(1, false);
const methodWrongArgument = widget.invoke(1);
const erroneousAssignment: (this: { id: string }, value: string) => number = widget.invoke;
