"""Extractor for source `demo-quiz` (a plain-text synthetic quiz)."""
import sys
from pathlib import Path

from examforge.extract import answer_key, mcq, stimulus
from examforge.extract.output import SourceOutput

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
text = (SRC / "raw" / "quiz.txt").read_text(encoding="utf-8")

questions_part, key_part = text.split("ANSWER KEY")
raw = mcq.split_questions(questions_part, n_choices=4)
print(mcq.summary(raw))
key = answer_key.parse_answer_key(key_part)

out = SourceOutput("demo-quiz")
out.add_raw(raw, key)

# Questions 1 and 2 are about the same text
pre = raw[0].pre
body = stimulus.reflow(stimulus.slice_between(pre, "For forty years"))
out.stimulus("T1", body, title="The Lighthouse")
out.group("G1", [1, 2], stimulus="T1")

out.write(SRC)
