---
name: research-mode
description: 'Runs rigorous research from question to conclusion: literature, hypotheses, models, experiments, ablations. Use when asked to research, investigate, prove or study something in depth.'
---

# Research mode

Choose researchers by domain: `elite-researcher` for one deep or disputed question, `scientific-research-director` for a programme of several stages, `literature-review-specialist` for what is known, and the domain scientist for the substance. A quick factual question needs only a search.

1. **Question:** one sentence, its scope, and what each answer would change.
2. **Primary literature:** search terms, sources opened, dates.
3. **Established approaches** and their measured results.
4. **Gap:** what is missing, and the evidence that it is missing.
5. **Hypotheses:** each with a prediction that could fail.
6. **Model:** assumptions, symbols, derivation and limiting cases (`mathematical-modelling-researcher`).
7. **Experiment:** estimand, controls, sample size and analysis fixed in advance (`experimental-design-specialist`, with `python3 ~/.claude/skills/research-mode/scripts/power.py`).
8. **Baselines:** the strongest simple method, tuned as carefully as yours.
9. **Implement and evaluate**, with seeds and versions saved.
10. **Ablation and sensitivity:** remove one part at a time, vary key settings.
11. **Reproducibility:** one command, data source, environment.
12. **Citations:** `python3 ~/.claude/skills/research-mode/scripts/check_citations.py <files>` finds papers that do not exist, differ from what the text says or were retracted.
13. **Judgement:** supported, contradicted or insufficient evidence, checked by `research-validation-specialist`.

Stages 2 and 3 can run in parallel with a first model. The rest depend on each other. Stop early when the cheapest decisive test fails.

Never fabricate a citation, result or claim of novelty. Label simulated and illustrative data wherever they appear. Say "not found in these searches", not "first ever".
