interface Step<T> {
    next(...[item]: [T] | []): number;
}
declare const step: Step<boolean>;
step.next("wrong");
step.next(undefined);
step.next(null);
step.next(true, false);
declare const wrongSpread: [] | [number];
step.next(...wrongSpread);

interface Lookup {
    choose<T = string>(...[input]: [] | [T]): T;
}
declare const lookup: Lookup;
lookup.choose<number>(undefined);
lookup.choose<number>(1, 2);

type ExtractArgs<F> = F extends (...args: infer P) => any ? P : never;
type StepArgs = ExtractArgs<Step<boolean>["next"]>;
declare const wrongArgs: [undefined];
const invalidArgs: StepArgs = wrongArgs;
const tooMany: StepArgs = [true, false];
