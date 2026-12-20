type F = (this: { id: string }, value: string) => number;
declare const free: F;
declare const bad: { id: number; method: F };
const noReceiverAndWrongArgument = free(0);
const _receiverAndWrongArg = bad.method(false);
const resultEvenOnError: string = free("valid");
const noReceiverAndMissingArity = free();
const nestedError = free(missing);
