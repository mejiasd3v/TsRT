interface Stepper {
    next(): { value: number; done: boolean };
}
function collect(iterator: Stepper): number[] {
    const result: number[] = [];
    for (let { value, done } = iterator.next(); !done; { value, done } = iterator.next()) {
        result.push(value);
    }
    return result;
}

declare const pair: { "first": number; 1: string };
declare const backing: string[];
declare const box: { count: number };
({ "first": box.count, 1: backing[0] } = pair);

declare const replacement: { value: number; count: number };
let active: { value: number; count: number } | undefined = replacement;
const assigned = ({ value: active.count } = active = replacement);
const retained: number = assigned.value;

declare const grouped: { box: { count: number }; amount: number };
let selected: { count: number } | undefined;
({ box: selected } = grouped);
const preserved: number = selected.count;
