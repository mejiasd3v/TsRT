class Measure {
    readonly label: string = "m";
    length: number = 0;
    wrong: string = 1;
    constructor(start: number) {
        this.length = start;
        this.length = "bad";
    }
    output(): number {
        return "bad";
    }
    missing(): number {}
    scale(factor: number): number {
        return this.length * factor;
    }
}
class ExtendedMeasure extends Measure {}
const badCtor = new Measure("bad");
const missingArg = new Measure();
const extraArg = new Measure(1, 2);
const wrongChild = new ExtendedMeasure(false);
const measure = new Measure(1);
measure.label = "changed";
measure.length = "long";
const missingMember = measure.noSuchMember;
const badCall = measure.scale("bad");
const wrongResult: string = measure.scale(2);
const missingShape: Measure = {length: 2};
Measure();
Measure = Measure;
const later = new Later();
class Later {}
