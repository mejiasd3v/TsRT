const templateReady = `ready`;
const exactTemplate: "ready" = templateReady;
const emptyTemplate: "" = ``;
function formatLocation(path: string, line: number, column: number): string {
    return `${path}(${line},${column})`;
}
function formatNested(path: string, line: number): string {
    return `file ${`at ${path}`}
${line}`;
}
const multiline: string = `first line
second line ${formatLocation("file.ts", 1, 2)}`;
const templateObject = {ready: 1};
const templateKey: number = templateObject[`ready`];
function isTemplateReady(value: "ready" | "pending") {
    if (value === `ready`) {
        const proof: "ready" = value;
        return proof;
    }
    return value;
}
