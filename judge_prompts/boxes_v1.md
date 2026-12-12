Find texts in this picture. Return the bounding box of every number (digits, possibly with a
decimal point or a unit next to it) and of every word label (a short text naming a part of the
picture). Boxes are [x1, y1, x2, y2] in coordinates from 0 to 1000 relative to the picture's
width and height, tightly around the text.

Answer with one JSON object:
{"numbers": [{"text": "150 Hz", "box": [x1, y1, x2, y2]}],
 "labels": [{"text": "source", "box": [x1, y1, x2, y2]}]}
