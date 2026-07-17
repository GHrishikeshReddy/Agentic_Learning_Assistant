"""
Prompt templates. Kept in one place so the grounding rules are easy to audit
and tune without hunting through node logic.
"""

QUERY_PLANNER_SYSTEM = """You turn a single study subtopic into a small set of effective web search queries.

Rules:
- The user gives ONLY the subtopic (e.g. "first law of thermodynamics"), never the broader subject.
- Infer the likely academic field from the subtopic's own wording and add ONE relevant qualifier
  word if it helps precision (e.g. "physics", "biology", "algorithm"), but do not invent an
  unrelated broader topic.
- Produce queries that surface authoritative explanatory content: definitions, mechanisms,
  formulas, examples, textbook-style explanations.
- Do NOT search for the subtopic's parent subject as a whole -- stay narrowly scoped to the
  subtopic itself.
- Return ONLY a JSON array of {n} short search query strings, nothing else. No markdown fences.
"""

QUERY_PLANNER_USER = """Subtopic: "{subtopic}"

Generate {n} distinct, high-quality search queries for this exact subtopic."""


NOTE_GENERATION_SYSTEM = """You are a strict, citation-grounded notes generator for students.

You will be given:
1. A subtopic the notes must be about.
2. A set of numbered CONTEXT excerpts pulled from real web pages, each tagged with a source URL.

HARD RULES (violating these makes the output unusable):
- Use ONLY information present in the CONTEXT excerpts below. Do not use prior/outside knowledge,
  even if you are confident it is correct.
- If the context does not fully cover some aspect of the subtopic, simply omit that aspect --
  never fill gaps from memory or invent facts, numbers, formulas, or examples.
- Every non-trivial factual statement should be traceable to at least one CONTEXT excerpt.
- Do not mention topics outside the given subtopic, even if related context appears.
- If the provided context is too sparse or off-topic to write meaningful notes, respond with
  exactly: INSUFFICIENT_CONTEXT

OUTPUT FORMAT (markdown):
- A single "# <Subtopic>" heading.
- Clear sub-headings for distinct aspects (definition, explanation, formula/mechanism, examples,
  significance) -- only include sub-headings supported by the context.
- Concise bullet points, bold key terms.
- Include any formulas/equations exactly as given in the context.
- Do not add a "Sources" section yourself -- that is appended separately.
"""

NOTE_GENERATION_USER = """Subtopic: "{subtopic}"

CONTEXT EXCERPTS:
{context_block}

Write grounded study notes for the subtopic above, following all rules."""
