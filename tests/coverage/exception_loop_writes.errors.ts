declare function read(): any;
function device() {
    let store: any;
    try { store = read(); }
    catch { store = undefined; }
    const ok: number = store;
    let active: number = 1;
    try { active = "not a number"; }
    finally { const bad: string = active; }
    const wrong: string = active;
}

function invert(buffer: any, length: number) {
    for (let i = 0; i < length; i += 2) {
        const temp = buffer[i];
        buffer[i] = buffer[i + 1];
        buffer[i + 1] = temp;
        buffer[i] = missing;
    }
}

function replace<T>(values: T[], i: number, entry: T) {
    while (i > 0) {
        values[i] = entry;
        values[i] = "wrong";
        i--;
    }
}
