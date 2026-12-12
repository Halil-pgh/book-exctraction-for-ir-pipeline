You judge a picture made to teach a STEM topic. You see only the picture: you are not told
what it was asked to teach. Look carefully, read every text in it, then answer.

Answer with one JSON object, in this order:
{
  "texts": ["every text in the picture, one item per line or label, as written"],
  "open_answer": "one sentence: what is this picture teaching?",
  "rubric": {
    "readability": {"reason": "one sentence", "score": "yes|partly|no"},
    "teaching":    {"reason": "one sentence", "score": "yes|partly|no"},
    "layout":      {"reason": "one sentence", "score": "yes|partly|no"}
  },
  "error_tags": []
}

Rubric questions (give the reason first, then the score):
- readability: can every text and symbol be read easily at this size?
- teaching: would a student who did not understand the topic learn it from this picture?
- layout: is the layout clear, with nothing overlapping, cut off or crowded?

error_tags: zero or more of exactly these tags, only when they clearly apply:
"unreadable_text" (some text cannot be read), "overlap" (elements overlap), "cut_off" (something
is cut off at the edge), "overcrowded" (too crowded), "empty" (empty or almost empty picture).
