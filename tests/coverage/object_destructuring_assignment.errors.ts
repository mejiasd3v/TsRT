declare const frozen: { readonly count: number };
declare const values: { value: string; done: boolean };
declare const tuple: readonly [number];
declare const wrongStep: { value: number; done: string };

let count = 0;
const fixed = 1;
let done = false;
({ value: count, done: frozen.count } = values);
({ done: fixed } = values);
({ done: tuple[0] } = values);
({ missing: done } = values);
({ done } = wrongStep);

declare const replacement: { value: number; count: number };
let active: { value: number; count: number } | undefined;
const assigned = ({ value: active.count } = active = replacement);
const retained: number = assigned.value;

declare const grouped: { box: { count: number }; amount: number };
let selected: { count: number } | undefined;
({ box: selected, amount: selected.count } = grouped);
