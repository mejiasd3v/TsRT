type ChooseFirst = <T>(head: T, ...tail: T[]) => T;
type TakeOptional = (value?: boolean) => string;
type CallbackArray = ((message: string) => void)[];
type Parenthesized = (number | string);
type TakesCallback = (callback: () => number) => Parenthesized;
type ReturnsCallback = () => (value: string) => boolean;
declare function timer(handler: (...args: any[]) => void, timeout: number): any;
