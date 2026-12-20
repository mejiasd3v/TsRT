interface ReceiverFluent {
    reset(value: number): this;
}

interface ReceiverDerived extends ReceiverFluent {
    size: number;
}

declare const receiverDerived: ReceiverDerived;
const badReceiverProperty: string = receiverDerived.reset(1).size;
const badReceiverArgument = receiverDerived.reset("wrong");

interface ReceiverOtherDerived extends ReceiverFluent {
    label: string;
}

declare const receiverEither: ReceiverDerived | ReceiverOtherDerived;
const notSingleReceiver: ReceiverDerived = receiverEither.reset(1);

interface ReceiverInvalidOverride extends ReceiverFluent {
    reset(value: number): ReceiverFluent;
}

type ReceiverInvalidAlias = this;
let receiverInvalidVariable: this;
declare function receiverInvalidReturn(): this;
