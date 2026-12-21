const escaped = /^(?:x|y)\/[a-z/]+$/dgiu;
const escapedInClass = /[^\\\]\/]+/;
const lookaround = /(?<=prefix)a(?!b)\d{2,4}?/sy;
const startsWithEquals = /=foo/i.test("=FOO");
let divisor = 24;
divisor /= 2;
const ratio = divisor / 3 / 2;
const lateRegex = ratio / /a/.lastIndex;
