const ratio = 8 / 2 / 2;
const eq = /=/g;
const escaped = /a\\\/b[\/]\w+/im;
const slashClass = /[/]/;
const openingBracket = /[[]/;
const nested = /[[a-z]--[aeiou]]/v;
const unicode = /λ😀/du;
function run(input: string): boolean {
    return /[0-9]+$/u.test(input);
}
