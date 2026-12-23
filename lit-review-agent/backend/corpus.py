"""FICTIONAL sample abstracts. These are not real papers and must not be cited as real sources."""

CORPUS = [
    {"id": "DOC-01", "title": "Sample study: chunk size and answer accuracy in retrieval pipelines", "year": 2024,
     "sample_size": 120, "limitations": "Tested on one domain only.",
     "text": "We tested how document chunk size affects answer accuracy in retrieval augmented generation. "
             "Smaller chunks improved precision for factual questions. Larger chunks helped with multi-step reasoning. "
             "Retrieval quality was measured on 120 questions."},
    {"id": "DOC-02", "title": "Sample study: evaluating retrieval augmented generation with human judgments", "year": 2025,
     "sample_size": 300, "limitations": "",
     "text": "We propose a protocol for evaluating retrieval augmented generation with human raters. "
             "Raters scored faithfulness and relevance of generated answers. Automatic metrics agreed with humans only weakly."},
    {"id": "DOC-03", "title": "Sample study: reranking for retrieval augmented generation", "year": 2023,
     "sample_size": 40, "limitations": "Small evaluation set; no error analysis.",
     "text": "A cross-encoder reranker improved the top results passed to the language model. "
             "Gains were largest for ambiguous queries. The evaluation used 40 queries."},
    {"id": "DOC-04", "title": "Sample study: hallucination rates in document question answering", "year": 2025,
     "sample_size": 850, "limitations": "Results depend on the chosen language model.",
     "text": "Language models answered questions about long documents with frequent unsupported statements. "
             "Providing retrieved passages reduced unsupported statements by a large margin. "
             "The study covered 850 questions across four model sizes."},
    {"id": "DOC-05", "title": "Sample study: embedding models for legal document search", "year": 2022,
     "sample_size": 60, "limitations": "",
     "text": "We compared sentence embedding models for searching legal contracts. "
             "Domain tuning improved recall for clause-level queries. The corpus contained 60 contracts."},
    {"id": "DOC-06", "title": "Sample study: soil moisture sensing with low-cost probes", "year": 2021,
     "sample_size": 200, "limitations": "Field conditions only.",
     "text": "Low-cost probes tracked soil moisture across two growing seasons. Calibration drift was the main error source."},
    {"id": "DOC-07", "title": "Sample study: conversational memory for retrieval augmented assistants", "year": 2025,
     "sample_size": 90, "limitations": "Simulated users rather than real users.",
     "text": "Assistants that stored past turns answered follow-up questions more consistently. "
             "Memory retrieval added latency. The evaluation used simulated conversations with 90 users."},
    {"id": "DOC-08", "title": "Sample study: citation grounding in generated research summaries", "year": 2024,
     "sample_size": 75, "limitations": "",
     "text": "Generated summaries cited source passages for most claims, but some citations pointed to unrelated text. "
             "Checking citations against passages caught most errors in the 75 summaries tested."},
]
