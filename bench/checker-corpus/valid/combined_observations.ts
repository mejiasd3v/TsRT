type Choice = number | string;
interface Box<T> { value?: T; }
type View<T> = Box<T>;
function keep<T>(arg: T): T { return arg; }
function show(box: View<Choice>): string {
    const value = box.value;
    if (value === undefined) { return "missing"; }
    if (typeof value === "number") {
        const score = value;
        return "score " + score;
    }
    const label = value;
    return label;
}
const emptyBox: Box<Choice> = {};
const inferred = keep(42);
const result = show(keep<View<Choice>>({ value: inferred }));
