interface PropertyA<T> { a: T }
interface PropertyB<T> { b: T }
interface Shared { pos: number; end: number }
declare namespace Model {
    interface Flag { kind: string }
}
interface One<T> extends PropertyA<T> {}
interface Both<T> extends PropertyA<T>, /* keep this trivia in the spans */ PropertyB<T>, Model.Flag {
    tag: string;
}
interface Public<T> extends PropertyA<T>,
    PropertyB<T>,
    Shared {}
