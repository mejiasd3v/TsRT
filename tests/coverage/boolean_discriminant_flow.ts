type Step<T> = { done: true; value: never } | { done: false; value: T };
function mapStep<T>(step: Step<T>): Step<number> {
    if (step.done) return step;
    return { done: false, value: 1 };
}

type Message = { failed: true; error: string } | { failed: false; value: number };
function readMessage(message: Message): string {
    if (!message["failed"]) {
        const value: number = message.value;
        return value.toString();
    } else {
        return message.error;
    }
}
