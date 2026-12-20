export class Flag {
    value: string;
    constructor(value: string) { this.value = value; }
}
function load(value: string): string;
function load(value: string) { return `shape ${/^[x]$/.test(value)}: ${value}`; }
const args: [string] = ["x"];
const flag = new Flag(...args);
const parts = { ...flag, "status": load(...args) };
try {
    if (!parts.status) throw new Flag("missing");
} catch (error) {
    void error;
} finally {
    const done = [...args, parts.status];
}
