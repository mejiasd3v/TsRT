interface Options<T> { value: T; }
type Builder<T> = (options: Options<T>, previous?: T) => T;
interface Host<T> { build: Builder<T>; }
interface Left<T> extends Host<T> { left: string; }
interface Right<T> extends Host<T> { right: number; }
function make<T>(host: Left<T> & Right<T>, item: T): T {
    return host.build({ value: item });
}
declare const host: Left<string> & Right<string>;
const text: string = make<string>(host, "a");
const wrong: number = host.build({ value: "b" });
host.build({ value: 1 });
