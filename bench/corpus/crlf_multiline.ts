// CRLF multiline fixture
export function compute(alpha: number, beta: number): number {
    /* multi-line CRLF comment
     * second line
     */
    const sum = alpha + beta; // inline comment
    const diff = alpha - beta;
    if (sum >= 10 && diff !== 0) {
        return sum * 2 + diff;
    }
    return sum / 2;
}

const text = "hello";
const other = 'world';
const done = true;