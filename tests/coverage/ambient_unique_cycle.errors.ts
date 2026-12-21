interface KeysConstructor {
    readonly prototype: Keyed;
    readonly token: unique symbol;
    readonly other: unique symbol;
}
interface Keyed {
    [Keys.token](): number;
    readonly [Keys.other]: string;
}
declare var Keys: KeysConstructor;
declare const record: Keyed;
declare const unrelated: unique symbol;

const wrongType: string = record[Keys.token]();
record[Keys.other] = "changed";
const wrongKey: keyof Keyed = unrelated;
const wrongShape: { [unrelated](): number } = record;

function shadow(Keys: { readonly token: typeof unrelated }): number {
    type Local = { [Keys.token](): number };
    const wrongIdentity: Local = record;
    return wrongIdentity[Keys.token]();
}
