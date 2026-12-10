On the Sign OCA template, give the address boxes these field types:

- **Address**: a box for the whole address. It prints on one line, without
  the country when the address is in the survey's own country.
- **Address: street**: the first box of an address in boxes. It starts an
  address question titled with the box's label.
- **Address: line 2**, **Address: city**, **Address: state**,
  **Address: ZIP code**, **Address: country**: the other boxes. Each joins
  the nearest street box above it in the same section. A part with no street
  above it is asked as a text of its own.

Then create the survey's questions from the form as usual (*Create questions
from the form*). Running it again after adding a box links the new box to
its address question rather than adding a question.

When the form has no box for the second line, the street box prints both
lines.

The links can be changed on each address question, in *Options > Printed
Form*.
