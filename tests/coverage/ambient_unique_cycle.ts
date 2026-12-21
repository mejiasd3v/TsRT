interface KeysConstructor {
    readonly prototype: Keyed;
}
interface Keyed {
    [Keys.token](): number;
    readonly [Keys.marker]: string;
}
interface KeysConstructor {
    readonly "token": unique symbol;
    readonly marker: unique symbol;
}
interface KeysConstructor {
    readonly token: unique symbol;
}
declare var Keys: KeysConstructor;
declare const record: Keyed;
declare const other: unique symbol;

const result: number = record[Keys.token]();
const prototypeResult: number = Keys.prototype[Keys.token]();
const value: string = record[Keys.marker];
const symbolKey: keyof Keyed = Keys.token;
const indexed: Keyed[typeof Keys.marker] = value;

function shadow(Keys: { readonly token: typeof other },
    local: { [other](): number }): number {
    type Local = { [Keys.token](): number };
    const accepted: Local = local;
    return accepted[Keys.token]();
}
