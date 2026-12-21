interface Step<T> {
    next(...[value]: [] | [T]): number;
}
declare const step: Step<string>;
const first: number = step.next();
const second: number = step.next("ok");
declare const tuple: [string];
const third: number = step.next(...tuple);
declare const empty: [];
const fourth: number = step.next(...empty);
declare const either: [] | [string];
const fifth: number = step.next(...either);

interface Lookup {
    choose<T = string>(...[input]: [] | [T]): T;
}
declare const lookup: Lookup;
const inferred: "picked" = lookup.choose("picked");
const fallback: string = lookup.choose();
const explicit: number = lookup.choose<number>();
declare const numeric: [] | [number];
const spreadInference: number = lookup.choose(...numeric);

type ExtractArgs<F> = F extends (...args: infer P) => any ? P : never;
type StepArgs = ExtractArgs<Step<string>["next"]>;
const args: StepArgs = [];
const argsWithValue: StepArgs = ["ok"];
declare const extracted: StepArgs;
step.next(...extracted);
