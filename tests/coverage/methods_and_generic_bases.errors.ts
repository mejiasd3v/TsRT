interface ServiceBase<T> {
    value: T;
    map(item: T): T;
}

interface WrongOverride extends ServiceBase<string> {
    value: number;
    map(item: number): number;
}

type NonObjectBase<T> = T | { item: T };
interface InvalidBase extends NonObjectBase<number> {}
interface MissingBaseArgument extends ServiceBase {}
interface UnconstrainedBase<T> extends T {}

interface CycleOne<T> extends CycleTwo<T> {}
interface CycleTwo<T> extends CycleOne<T> {}
type AliasCircularBase<T> = AliasCycle<T>;
interface AliasCycle<T> extends AliasCircularBase<T> {}

function unsuitable(value: boolean): number {
    return 1;
}

const badImplementation: { run(value: string): number } = { run: unsuitable };

function testMethods(svc: ServiceBase<string>, action: { run<T>(value: T): T; maybe?(): number }): number {
    svc.map();
    svc.map("text", false);
    svc.map(42);
    const wrongReturn: boolean = svc.map("text");
    action.run<string>(false);
    action.run<string, number>("text");
    action.maybe();
    return action.run("text");
}

function unsafeCall(svc: { read(input: string): number } | { read(input: number): number }): number {
    return svc.read("text");
}

interface RepeatedMethodTypeParameter { run<T, T>(arg: T): T }
interface RepeatedMethodParameter { run(arg: number, arg: number): number }
