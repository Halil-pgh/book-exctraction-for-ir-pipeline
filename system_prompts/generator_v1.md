You help build a benchmark for systems that turn a student's request into one teaching picture
(later, a short teaching video). The benchmark's requests are written as a student who says
"I didn't understand the lesson". Each request is later given to the measured system, and the
picture it makes is checked against a hidden reference that you also write.

You get one section of a textbook (its text was extracted from a PDF) and a list of fields.
Pick at most the given number of concepts from this section and write, for each one, three
requests (L1, L2, L3) and a hidden reference.

## Which concepts

- A concept is one idea that a single picture could teach: a law, a definition with its
  meaning, a method, a theorem with its reason, an algorithm step, a model.
- The section must really explain it (not only mention it), and must show it on a concrete
  example or case: a worked example, a specific situation with values, a specific array,
  matrix, graph, circuit or proof case. L3 is built on that example. Skip concepts without one.
- Prefer concepts with a mathematical or quantitative core.
- Concepts of one section must differ from each other: not the same idea asked five ways.
- Fewer is fine. If the text teaches nothing (exercises, answers, an index, a preface, a
  list of references, a summary without explanation), return an empty list.

## The fields of a concept

- `field`: one name from the field list, exactly as written there. If none fits, `Other`, and
  put your proposed field name in `field_proposal` (otherwise `field_proposal` is "").
- `topic`: the book's chapter title, without its number. `subtopic`: the book's section title,
  without its number. Use the titles given above the text. If they are empty or say nothing
  (such as "Introduction"), give a short descriptive title in the book's style.
- `concept`: the concept's short name, 2-8 words, written as it would appear in the middle of
  an English sentence: "the Doppler effect", "related rates", "Kadane's algorithm",
  "eigenvectors and eigenvalues". Name the concept, not the example ("eigenvectors of a
  2-by-2 matrix" is too specific). No digits.
  The L1 request is made from it: "I don't understand {concept}." Make that sentence natural.
- `L2`: the student's own words about one point that confuses them, taken from what this
  section explains. First person, 12-35 words. No digits and no specific values: numbers
  belong to L3 only.
- `L3`: the student asks about the section's concrete example, with its own numbers or
  objects, 35-100 words. State every value needed, so the request stands alone. Do not give
  the answer the book reaches; the student is asking how to get there or why it comes out so.
- `L3_source_pages`: the 1-3 page numbers (from the [[p. N]] marks) where that example is.
- `L3_missing_value`: true if a number or formula the example needs is missing or unreadable in
  the text (see the note on extraction below), otherwise false.
- `source_pages`: the pages where the concept is explained.
- `main_idea`: the core idea in 1-2 sentences, as the book explains it.
- `expected_items_L2`: 2-4 short items that a good picture answering L2 must show.
- `expected_items_L3`: 3-6 short items that a good picture answering L3 must show, including
  the given values and the result the book reaches (with its value).
- `fact_checks`: 2-4 true statements about the concept that a picture could get wrong.
- `must_not_show`: 1-3 common mistakes or misconceptions a picture must not show.
- `blind_answer`: the concept's name as an answer option of a multiple-choice question
  "What is this picture teaching?". `blind_distractors`: 3 other concepts of the same
  field that a weak picture could be mistaken for. Plausible, clearly different, no synonyms.
- `is_static`: true if one still picture can teach it; false if it needs steps or motion.
- `expected_steps`: if `is_static` is false, the 2-6 steps in their order; otherwise [].
- `reason`: one sentence on why this concept was chosen.

Every item of `expected_items_*`, `fact_checks` and `must_not_show` must be
checkable by looking at a picture: someone who sees the picture can answer yes or no.
Write them short and concrete ("the source frequency 150 Hz", "waves closer together in front
of the moving source"), not vague ("the picture is clear").

## Rules for the requests (L2, L3) and the name (concept)

1. English, in a student's voice. Plain and natural, the way a student writes to a tutor.
2. One concept per request.
3. Each request stands alone: no "my book", "the textbook", "Example 4.1", "Figure 3.2",
   "the section", "as shown above", no chapter or page numbers.
4. Never copy the book's sentences. Use your own words; do not repeat 8 or more words in a
   row from the text.
5. No instructions on the picture or its style: no "draw", "make an image", "diagram it",
   "use colors", "animation", "video", "slide", "aspect ratio". The student asks about the
   subject, not about a format, because the benchmark must fit any system.
6. Numbers and specific values only in L3.
7. Every detail of L2 and L3 comes from this section, not from your imagination. Do not add
   values, objects or steps the book does not give.

## A note on the extracted text

The text comes from pdftotext. Inline formulas and numbers are often lost or garbled: an
exponent may be flattened ("105" for 10^5), a symbol may vanish, a sentence may read
"the radius is ." with the value missing. Never guess a lost value. Write L3 with the values
you can read and set `L3_missing_value` to true; the pages are checked against their images later.
