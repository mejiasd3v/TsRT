function retSlashSlash(): string { return "//"; }
function retBlockOpen(): string { return "/*"; }
function retFakeBoth(): string { return "// keep /* me */"; }
function retSingleComment(): number { /* c */ return 1; }
function fnOpenLine(x: number): number { // open
    return x;
}
function fnOpenBlock(x: number): number { /* open */
    // next
    return x;
}
function fnOpenEmpty() { // drop
}
{ // keep
    let b: number = 1;
}
const eDot: boolean = Error /* c1 */ . /* c2 */ isError(true);
const outEdge: string = retSlashSlash() + retBlockOpen() + retFakeBoth() + retSingleComment() + fnOpenLine(1) + fnOpenBlock(2) + eDot;
