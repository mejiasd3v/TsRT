interface Wrapper {
    new (tag: string): { value: string };
    new (tag: number): { count: number };
    (tag: string): string;
    (tag: number): number;
}
declare const overloaded: Wrapper;
const badCall = overloaded(false);
const badNew = new overloaded(false);
const used = new overloaded(1);
const wrong: string = used.count;
