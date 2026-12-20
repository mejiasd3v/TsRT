type Result<T> = T extends { value: infer U } ? U : never;
type Constrained<T> = T extends infer U extends { id: number } ? U : never;
type Indexed<T, K extends keyof T> = T[K];
type Transfer<T> = { -readonly [K in keyof T as K]-?: T[K] };
type Elements = [head?: number, ...tail: string[]];
type Unnamed = [string?, ...number[]];

declare namespace Model { function identity<T>(value: T): T }
type Query = typeof Model.identity<number>;
interface InstanceInfo { readonly "prototype": RegExp }
interface Source<T> {
    next(...[value]: [] | [T]): T;
}
