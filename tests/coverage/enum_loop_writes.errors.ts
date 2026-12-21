declare enum Bits { Reset = 0, Text = 1, Number = 2 }
declare enum Other { Zero, First }
function makeScanner(input: number) {
    let flags: Bits;
    return function scan(more: boolean) {
        flags = Bits.Reset;
        while (true) {
            switch (input) {
                case 0:
                    flags |= Bits.Number;
                    continue;
                case 1:
                    flags = Bits.Text;
                    break;
                case 2:
                    flags &= Bits.Text;
                    flags ^= Bits.Number;
                    flags |= "oops";
                    return true;
                case 3:
                    flags = Other.First;
                    return false;
            }
            if (more) continue;
            return false;
        }
        const stale: Bits.Reset = flags;
    };
}
const bad: string = makeScanner(0)(true);
