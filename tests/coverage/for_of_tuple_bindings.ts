function tagged(rows: [number, string][]): string {
    let code = 1;
    for (let [code, text] of rows) {
        code = code + 1;
        if (code > 4) continue;
        const result: string = text;
        return result;
    }
    for (const [, text] of rows) {
        const result: string = text;
        if (result === "a") break;
    }
    return code.toString();
}
