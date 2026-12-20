namespace Config {
    export interface Options { value: number; }
}

const evaluate = (options: Config.Options): number => {
    const saved = options.value;
    const nested = (extra: number): number => saved + extra;
    return nested(1);
};
const result = evaluate({ value: 4 });
