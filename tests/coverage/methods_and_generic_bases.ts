interface LeafService extends RelayService<string> {
    label: string;
}

interface RelayService<T> extends CoreService<[T, number]> {
    ready: boolean;
}

interface CoreService<T> {
    payload: T;
    read(input: T): T;
    pair<U>(input: U): [T, U];
    identity<T>(input: T): T;
    optional?(): T;
}

type WrappedService<T> = CoreService<T>;
interface WrappedStringService extends WrappedService<string> {
    label: string;
}

function verifyService(svc: LeafService, wrapped: WrappedStringService): string {
    const inherited: [string, number] = svc.payload;
    const returned: [string, number] = svc.read(["item", 1]);
    const inferred: [[string, number], boolean] = svc.pair(true);
    const explicit: [[string, number], number] = svc.pair<number>(1);
    const isolated: boolean = svc.identity(true);
    const label: string = wrapped.read("label");
    if (typeof svc.optional === "function") {
        const optionalResult: [string, number] = svc.optional();
        const guardRead: string = optionalResult[0];
    }
    const detachedRead = svc.read;
    const text: string = detachedRead(["a", 2])[0];
    return text + returned[0] + label;
}

function twice(count: number): number {
    return count + count;
}

function relayGeneric<T>(item: T): T {
    return item;
}

const inlineWorker: { twice(count: number): number; echo<U>(item: U): U } = { twice, echo: relayGeneric };
const arithmetic: number = inlineWorker["twice"](2);
const workerLabel: string = inlineWorker.echo("present");

function commonCall(worker: { read(input: number): number } | { read(input: number): string }): string | number {
    return worker.read(3);
}

function readFromMethod<T>(source: { read(): T }): T {
    return source.read();
}

function scoreFromMethod(): number {
    return 17;
}

const inferredFromMethod: number = readFromMethod({ read: scoreFromMethod });
