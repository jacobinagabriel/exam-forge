"""Helpers imported by the per-source extractors (data/sources/<slug>/extract_<slug>.py).

Typical extractor::

    from examforge.extract import pdf_text, mcq, answer_key, stimulus
    from examforge.extract.output import SourceOutput

    text = pdf_text.pdf_to_text(src / "raw" / "exam.pdf")
    raw = mcq.split_questions(text)
    key = answer_key.parse_answer_key(pdf_text.plain_text(src / "raw" / "key.pdf"), start="Role name")
    out = SourceOutput("my-source")
    out.add_raw(raw, key)
    out.write(src)
"""
