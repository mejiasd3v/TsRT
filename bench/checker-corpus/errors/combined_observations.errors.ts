type Choice = number | string;
interface Box<T> { value?: T; }
function keep<T>(arg: T): T { return arg; }
const wrongMember: Choice = true;
const badBox: Box<number> = { value: "bad" };
const wrongArg = keep<number>("bad");
function pick(input: Choice): number {
    if (typeof input === "string") { return 0; }
    const narrowed = input;
    const expectedText: string = narrowed;
    return narrowed;
}
function read(box: Box<number>): number {
    return box.value;
}
