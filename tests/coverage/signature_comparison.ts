interface Small { small: number }
interface Large { large: number }
declare const weakSmall: { (value?: Small): void };
declare const weakLarge: { (value?: Large): void };
declare const genericMake: { new <T>(value: T): T };
declare const concreteMake: { new (value: string): number };
const weakOverlap = weakSmall === weakLarge;
const erasedOverlap = genericMake === concreteMake;
