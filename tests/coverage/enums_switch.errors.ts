declare enum State { Idle = 0, Running = 2, Done = 3 }
declare enum Mode { Idle = 0, Running = 2, Done = 3 }
declare enum Label { Left = "left", Right = "right" }
const numeric: State = 9;
const otherEnum: State = Mode.Idle;
const wrongMember: State.Done = State.Running;
const rawText: Label = "left";
const missing = State.Missing;
State.Idle = 0;
const wrongReverse: number = State[0];
const impossible: boolean = State.Running;

function illTyped(value: number): void {
    switch (value) {
        case "wrong": break;
        case 0:
            const text: string = value;
            break;
        default: break;
    }
}
function partial(flag: boolean): number {
    let result: number;
    switch (flag) {
        case true: result = 1; break;
    }
    return result;
}
