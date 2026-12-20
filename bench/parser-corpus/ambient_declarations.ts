/* detached */

/** ambient variables */
declare /* modifier */ var ambientCount: number, ambientLabel: string;
declare let ambientReady: boolean
declare const ambientOptions: AmbientOptions;
declare function ambientPick<T>(value: T): T;
declare function ambientValue(): number
declare interface AmbientOptions {
    label: string;
}

const declare = ambientPick(ambientLabel);
declare
ambientValue();
const ambientResult = { declare, ready: ambientReady, count: ambientCount };
