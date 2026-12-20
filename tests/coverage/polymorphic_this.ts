declare namespace ReceiverTypes {
    interface Builder<T> {
        set(value: T): this;
        attach<U>(value: U): this;
        maybe?(): this;
    }

    interface StringBuilder extends Builder<string> {
        size: number;
    }
}

declare const receiverBuilder: ReceiverTypes.StringBuilder;
const retainedSize: number = receiverBuilder.set("text").attach(123).size;
const extractedSet = receiverBuilder.set;
const extractedResult: ReceiverTypes.StringBuilder = extractedSet("text");
const optionalReceiver = receiverBuilder.maybe;
if (typeof optionalReceiver === "function") {
    const optionalSize: number = optionalReceiver().size;
}

interface ReceiverFixed {
    self(): ReceiverFixed;
}

interface ReceiverRefined extends ReceiverFixed {
    self(): this;
    label: string;
}

declare const receiverRefined: ReceiverRefined;
const refinedLabel: string = receiverRefined.self().label;

interface ReceiverOther extends ReceiverTypes.Builder<string> {
    label: string;
}

declare const receiverUnion: ReceiverTypes.StringBuilder | ReceiverOther;
const retainedUnion: ReceiverTypes.StringBuilder | ReceiverOther = receiverUnion.set("text");
