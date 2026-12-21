function show(value: string) { return `row\r\n${value}\t`; }
const line = `first\n${"second"}\u0021`;
const match: "first\nsecond!" = line;
const wrong: "no" = line;
const escaped = `\`\${notAVariable}\``;
const value: "`${notAVariable}`" = escaped;
const inferred = show("ok");
const bad: number = inferred;
const same = "a" === "\x61";
const diff = "a" === "\x62";
