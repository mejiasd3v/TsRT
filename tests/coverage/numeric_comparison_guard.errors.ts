interface Entry { pos: number; }
declare const entries: Entry[] | undefined;
declare const pos: number;
const visible = entries && entries.length && pos !== entries[0].pos && pos > 0;
const ok: boolean | 0 | undefined = visible;
const missingZero: boolean | undefined = visible;
const missingEntries: boolean | 0 = visible;
if (entries && entries.length && entries[0].pos !== pos) {
    const first: number = entries[0].pos;
    const wrong: string = entries[0].pos;
}
