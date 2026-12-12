"""irbench: 'I don't understand' STEM prompts from textbook PDFs, and an image generator measured with them.

The steps (see ARCHITECTURE.md) read and write one study folder, studies/<name>/:

    prepare         PDFs -> books.csv, page texts, chunks.csv
    generate        chunks -> candidate concepts with L1/L2/L3 and a hidden reference (claude -p)
    dedup           duplicates removed (embeddings + claude -p) -> concepts.csv
    names           chapter/section names of different books joined under one name
    select          --max-concepts applied, L3 numbers checked against page images -> prompts.csv
    fact-check      facts of the references checked by a second model family (OpenRouter)
    probe           the "default" probe: how close L3 is to what Claude shows from L1 alone
    bias            a second reference written by the second family, for the bias measure
    run             the measured system (irpipe) run on every prompt -> images.csv
    evaluate        programmatic checks and the VLM judge -> scores.csv
    validate-judge  the judge tested with perturbed pictures, mismatched pairs and repeats
    report          coverage report (HTML), galleries and the review page

Every step can stop and start again: what is done is kept and skipped.
"""

__version__ = "0.1.0"
