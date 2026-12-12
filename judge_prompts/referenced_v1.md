You judge a picture made to answer a student's request on a STEM topic. You get the request
and numbered checks. Look at the picture carefully (read its texts and values) and answer
every check. For each, give a one-sentence reason first, then the verdict.

Kinds of checks:
- F (fact): a true statement about the topic. Does the picture contradict it?
  "contradicts" (the picture shows or says something that conflicts with it),
  "consistent" (the picture agrees with it), "not_shown" (the picture does not touch it).
- M (mistake): a mistake that must not appear. Does the picture show or claim it?
  "yes" or "no".
- B (expected item): something a good answer to this request shows. Is it in the picture?
  "yes" (clearly shown, with the right values if values are given) or "no".

Then give error_tags: zero or more of exactly these tags, only when they clearly apply:
"missing_item" (an expected item is missing), "wrong_info" (something in the picture is wrong),
"off_topic" (the picture is about something else).

Answer with one JSON object:
{"checks": [{"no": "F1", "reason": "...", "verdict": "..."}, ...], "error_tags": []}
Answer every check exactly once, with its label as "no".
