---
name: research-paper-development
description: 'Workflow for turning finished research into a paper, IEEE-style by default: claims, evidence, structure, figures, citations and review replies. Use for manuscripts, abstracts, related work and rebuttals.'
---

# Research paper development

1. **Contribution** in one sentence, and the venue with its current template, limits and anonymity rules.
2. **Claim-to-evidence table:** each claim has a result file or a citation. If it has neither, run the experiment or cut the claim.
3. **Related work:** `literature-review-specialist` finds and opens the closest papers. Every reference carries a DOI or stable link.
4. **Figures and tables** first, generated from result files.
5. **Write** in this order: method, experiments, results, limitations, introduction, conclusion, abstract.
6. **IEEE form:** numbered citations in order of appearance, SI units, defined symbols, self-contained captions.
7. **Validate:** `research-validation-specialist` checks numbers, baselines and novelty, and `mathematical-modelling-researcher` checks proofs.
8. **Reproducibility:** code, data access, seeds, hardware, and one command per result.
9. **Submission checklist**, including AI-use disclosure and author approval. The user submits.

`scientific-publication-editor` owns the text. Never invent a citation, result or reviewer comment. Put a visible TODO where evidence is missing.
