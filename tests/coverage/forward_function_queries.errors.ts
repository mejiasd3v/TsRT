function render() {
    let write = writeBase;
    function invoke(value: string, callback: typeof write, repeat: number) {
        return callback(value, repeat);
    }
    function writeBase(label: string, repeat: number) {
        return format(label, repeat);
    }
    function format(label: string, repeat: number) {
        return label + repeat;
    }
    const text: string = invoke("x", write, 2);
    const invalid: number = invoke("x", write, 2);
    invoke("x", write, false);
    invoke("x", format, 2);
}
function callLater(callback: typeof later) {
    return callback("wrong");
}
function later(value: number): number {
    return value;
}
