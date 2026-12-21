interface General {
    narrow(): this is Specific;
    name: string;
}
interface Specific extends General { value: number; }
declare const source: General;
if (!source.narrow()) {
    const invalid: number = source.value;
}
declare const unrelated: { narrow(): this is { value: string } };
const assigned: { narrow(): this is { value: number } } = unrelated;
declare const booleanOnly: { narrow(): boolean };
const assignedBoolean: { narrow(): this is { value: number } } = booleanOnly;
declare const argumentOnly: { narrow(x: unknown): x is { value: number } };
const assignedArgument: { narrow(x: unknown): this is { value: number } } = argumentOnly;
class BadReceiver {
    check(): this is { value: number } {
        return "false";
    }
}
type InvalidConstructor = new () => this is Specific;
