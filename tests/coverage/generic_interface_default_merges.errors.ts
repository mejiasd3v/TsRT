interface WrongDefault<T extends string = "left"> { first: T }
interface WrongDefault<T extends string = "right"> { second: T }
interface WrongConstraint<T extends string> { first: T }
interface WrongConstraint<T extends number> { second: T }
interface InvalidDefault<T extends string> { first: T }
interface InvalidDefault<T extends string = number> { second: T }
interface ContributedConstraint<T = number> { first: T }
interface ContributedConstraint<T extends string> { second: T }
interface LateReference<T, U> { first: T }
interface LateReference<T = U, U = number> { second: U }
interface RequiredAfter<T, U> { first: T }
interface RequiredAfter<T = string, U> { second: U }
interface AddedConstraint<T> { first: T }
interface AddedConstraint<T extends string> { second: T }
declare const wrongArgument: AddedConstraint<number>;
