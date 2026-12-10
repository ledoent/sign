On the Sign OCA template, give the address boxes these field types:

- **Address**: a box for the whole address. It prints on one line, without
  the country when the address is in the survey's own country.
- **Address: street**: the first box of an address in boxes. It starts an
  address question titled with the box's label.
- **Address: line 2**, **Address: city**, **Address: state**,
  **Address: ZIP code**, **Address: country**: the other boxes.

Then create the survey's questions from the form as usual (*Create questions
from the form*). Each part box joins the street box it belongs to: the
nearest one above it or on its row, on the same page and in the same
section, preferring a street in the same column. Two addresses side by side
therefore each keep their own boxes, and a box placed a little higher than
its street still counts as on its row.

A part box is asked as a text of its own when it has no street, or when its
street already has a box for that part. It is merged into the address
question later, when its street is placed and the questions are created
again, as long as nobody has answered it. Running it again after adding a
box links the box to its address question rather than adding one. A part box
marked required makes the whole address required.

When printing:

- the street box prints the second line too when the form has no box for
  it;
- the state prints by its code ("PA");
- when the form has no box for the country, an address abroad names its
  country after the city ("Toronto, Canada").

The links can be changed on each address question, in *Options > Printed
Form*. Changing an address question to another type releases its boxes: they
are asked again the next time the questions are created.
