let assignmentLeft = 0;
let assignmentRight = 1;
const assignmentRow = { first: 0, 0: 1 };

assignmentLeft /* target */ = assignmentRight = 2 + 3;
assignmentRow[0] = assignmentLeft;
assignmentRow.first = (assignmentRight = assignmentRow[0]);
(assignmentLeft) = assignmentRow.first;
