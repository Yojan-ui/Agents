---
name: ml-research
description: 'Workflow for machine-learning problems with baselines, leak-free splits, ablations and honest metrics. Use for prediction, classification, forecasting and model improvement.'
---

# Machine-learning research

1. **Frame:** target, unit, moment of prediction, action taken, cost of each error.
2. **Data check:** `data-science-researcher` verifies grain, duplicates, missing values and label quality.
3. **Split the way it will be used:** by time, user or site. Fit all preprocessing inside the training fold.
4. **Baselines:** `python3 ~/.claude/skills/ml-research/scripts/baselines.py data.csv --target <column>`, with `--time <column> --horizon <rows>` for a forecast. Its best line is the number to beat. Add a tuned simple model.
5. **Metric** tied to the decision, plus calibration and results by group.
6. **Experiment** one change at a time. Log data version, configuration, seed and every result.
7. **Read the errors:** `python3 ~/.claude/skills/ml-research/scripts/residuals.py scored.csv --actual <column> --pred <column>`, with `--time` and `--series` for a forecast. A missing effect usually gains more than another algorithm.
8. **Stress:** shuffled labels, best feature removed, shifted period, several seeds.
9. **Ablate** each part you keep.
10. **Test set once**, with an interval.
11. **Decide:** ship, continue or do not use ML. Include latency and cost.

Agents: `ml-research-scientist` leads, `deep-learning-architect` joins only when a custom network is justified, and `ai-architecture-researcher` covers LLM, retrieval and agent systems. For training runs load `model-training`. For serving, use `mlops-engineer` with `backend-architect`.
