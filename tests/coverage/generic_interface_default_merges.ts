interface OmittedDefault<T extends string = "default"> { first: T }
interface OmittedDefault<T extends string> { second: T }
declare const repeated: OmittedDefault;
const first: "default" = repeated.first;
const second: "default" = repeated.second;
interface AddedDefault<T extends string> { first: T }
interface AddedDefault<T extends string = "later"> { second: T }
declare const late: AddedDefault;
const lateFirst: "later" = late.first;
const lateSecond: "later" = late.second;
interface AddedConstraint<T> { first: T }
interface AddedConstraint<T extends string> { second: T }
declare const constrained: AddedConstraint<"chosen">;
const chosen: "chosen" = constrained.second;
interface Dependent<T, U extends T> { first: T; second: U }
interface Dependent<T = "exact", U extends T = T> { third: U }
declare const dependent: Dependent;
const exact: "exact" = dependent.third;
declare const special: Dependent<string, "specific">;
const specific: "specific" = special.first.length ? special.third : special.second;
