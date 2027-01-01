---
name: real-data-training
description: 'Workflow for finding real datasets and training on them: search, licence, checks, leak-free split, comparison with the old model. Use when real data is wanted or a model learned from made-up data.'
---

# Train on real data

1. **Need.** From the code, write one line each: what one example is, the fields known at prediction time, the target, the population, place and period, the metric that matters. Note every place where the project uses made-up data today.
2. **Search.** `python3 ~/.claude/skills/real-data-training/scripts/find_datasets.py "two or three general words"`. Repeat with other words. Then search the web for Kaggle, UCI, OpenML, official statistics and the data behind key papers. Never include a project, company or customer name.
3. **Shortlist three** in a table: fit to step 1, collector and method, licence, size, period, known problems. Follow each copy back to its original page, because re-uploads often carry the wrong licence. Words like "synthetic" or "simulated" rule a set out as real. Where a set was merged from others, such as weather added to sales, each part has its own terms.
4. **Choose** the best fit and say why. Ask the user first if it needs an account, payment or over 1 GB, holds personal data, or its licence does not allow the intended use, such as commercial use.
5. **Store.** Raw file in `data/raw/`, ignored by git and never edited. A script downloads it and verifies the checksum. `data/DATASETS.md` records source, licence, version, date, sha256 and how it was collected.
6. **Check.** `python3 ~/.claude/skills/real-data-training/scripts/check_dataset.py FILE --target COLUMN`, plus `--test`, `--group` and `--time` when they apply. Explain or fix each LEAK and OVERLAP before the first fit, because a late finding means training again.
7. **Split before fitting**, by time if the model predicts the future and by person, device or site if these repeat. Lock the test part away.
8. **Train** in this order: the plainest guesses (`python3 ~/.claude/skills/ml-research/scripts/baselines.py FILE --target COLUMN`, with `--time COLUMN --horizon ROWS` for a forecast), a simple model that suits the target, the project's current model, then an improvement. Suited means Poisson regression for counts, a log scale for prices, logistic regression for yes or no, with a trend and seasons when rows follow time. Choose between models on the training part only, then compare on the same real test rows over several seeds. Time one fit on a tenth of the rows first. If the comparison would take over five minutes, shrink it. Run the full comparison once. Load `model-training` for fine-tuning or GPU runs.
9. **Report honestly.** Old against new on real data with the spread, the groups where it fails, and what this dataset cannot show. A worse score on real data than on synthetic data is a true result. Keep synthetic rows labelled and out of every test set.
10. **Connect it.** Put the model behind the project's existing interface, run its tests, and give the one command that repeats everything.

Agents: `real-data-specialist` owns this. `ai-model-training-engineer` takes long or GPU runs, `ml-research-scientist` the method, and `research-validation-specialist` checks the final claim.
