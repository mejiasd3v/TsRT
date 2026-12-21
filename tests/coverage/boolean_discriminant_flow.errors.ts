type Message = { failed: true; error: string } | { failed: false; value: number };
function afterAssignment(message: Message, replacement: Message): string {
    if (message.failed) {
        const prior: string = message.error;
        message = replacement;
        return prior + message.error;
    }
    return "";
}
type Mixed = { failed: boolean; error: string } | { failed: false; value: number };
function broadTag(message: Mixed): number {
    if (!message.failed) return message.value;
    return 0;
}
