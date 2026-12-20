const number = 2;
const plain = `plain`;
const many = `a${number}b${number + 1}c`;
const nested = `a${number ? `inside ${number}` : `other`}b`;
const object = `a${({ value: 1 }).value}b`;
const escapes = `\`${number}\${notAnExpression}\n\u{1f4a1}\0`;
const comment = `a${ /* left */ number /* right */ }b`;
const multi = `first
  ${number}
last`;
const unicode = `mañana λ`;
