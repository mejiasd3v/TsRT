interface Push<T> {
    push(...values: T[]): void;
}
interface NumberPush extends Push<number> {}
declare const buffer: NumberPush;
buffer.push(1, "wrong", 3);

declare function needsHead(head: number, ...tail: string[]): void;
needsHead();
needsHead(1, "fine", 2);

declare const invoked: (a?: number, b?: string) => void;
invoked("wrong");
invoked(1, "fine", 2);

function first<T>(head: T, ...tail: T[]): T { return head; }
first(1, "wrong");

function wrongDefault(value: number = "wrong") { return value; }
function forward(first: string = second, second = 1) { return first; }
function selfDefault(value = value) { return value; }
function invalid(requiredFirst?: number, required: string) { return required; }
function initialScope(value = bodyOnly) { var bodyOnly = 1; return value; }
declare function scalarRest(...value: number): void;
declare function implicitRest(...value): void;

function beforeRequired(count = 0, label: string): string { return label; }
beforeRequired("missing");
