interface Receiver<T> { value: T; }
function replace<T>(this: Receiver<T>, next: T): T {
    return next;
}
const wrongResult: (next: string) => number = replace;
const wrongContext: (this: Receiver<number>, next: string) => string = replace;
const correctLater: (next: string) => string = replace;
const confirmed: string = correctLater("good");
const accepted = { value: 1, replace };
accepted.replace("bad");
replace(1);
replace();
replace<number>(1, 2);

function bare<T>(this: T, value: T): T {
    return value;
}
bare<void>(undefined);
bare(1);
bare<number>(1);
