function select(value: number): number {
    switch (value) {
        case 0:
        case 1: return 1;
        case 2: {
            switch (value) {
                default: break;
            }
            return 2;
        }
        default:
            if (value) break;
            return 3;
    }
    return 4;
}

function readSwitch(value: number): void {
    switch /* expression */ (value) {
        case 1: /* leading */ value; // trailing
        case 2:
            break /* semicolon */;
        default:
            break
    }
}
