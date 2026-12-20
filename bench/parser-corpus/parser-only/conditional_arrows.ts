declare const enabled: boolean;
const handle = enabled
    ? (value: number, message?: string): number => value + (message ? message.length : 0)
    : (value: number): number => value;
const identifier = 3;
const paren = enabled ? (identifier) : (value: number): number => value;
const explicit: (value: number) => number = enabled ? (value): number => value : (value: number) => value;
const empty = enabled ? (): number => 1 : (): number => 2;
