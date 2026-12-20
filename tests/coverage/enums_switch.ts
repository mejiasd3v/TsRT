declare enum State { Idle = 0, Running = 2, Done = 3 }
declare enum Label { Left = "left", "right member" = "right" }
interface Check { state: State; label: Label; }
const value: Check = { state: State.Running, label: Label["right member"] };
const literal: 2 = State.Running;
const named: State.Done = State.Done;
const label: "left" = Label.Left;
const reverse: string = State[2];
const copy = State;
const copied: State = copy.Idle;
declare const numberInput: number;
const widened: State = numberInput;

function describe(state: State): string {
    switch (state) {
        case State.Idle:
        case State.Running:
            const group: State.Idle | State.Running = state;
            return "active";
        case State.Done:
            const done: State.Done = state;
            return "done";
    }
}
function define(input: "left" | "right", condition: boolean): number {
    let answer: number;
    switch (input) {
        case "left":
            if (condition) {
                answer = 1;
                break;
            }
            answer = 2;
            break;
        default:
            const right: "right" = input;
            answer = 3;
    }
    return answer;
}
function nested(a: boolean, b: boolean): boolean {
    let result: boolean;
    switch (a) {
        case true:
            switch (b) {
                case true: result = false; break;
                case false: result = true; break;
            }
            break;
        case false:
            result = false;
            break;
    }
    return result;
}
function fallthrough(value: 0 | 1 | 2): number {
    let total = 0;
    switch (value) {
        case 0:
            total = 1;
        case 1:
            const group: 0 | 1 = value;
            total = total + 2;
            break;
        default:
            const two: 2 = value;
            total = 4;
    }
    return total;
}
function f(value: number | string): number {
    switch (typeof value) {
        case "string": return value.length;
        case "number": return value;
    }
}
function other(value: number | undefined): number {
    switch (typeof value) {
        case "undefined": return 0;
        default: return value;
    }
}
