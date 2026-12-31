---
name: model-training
description: 'Workflow for training and fine-tuning runs: data checks, pilot, LoRA or full tuning, distributed setup, evaluation and hand-over. Use when a model has to be trained, tuned, resumed or debugged.'
---

# Model training

1. **Is training needed?** Compare prompting, retrieval and a pretrained model on the evaluation set first.
2. **Data:** licence, personal data, duplicates, overlap with evaluation, lengths, template. Read 20 samples as the model will see them.
3. **Budget:** parameters, memory, hours and cost. Get approval before a paid or multi-hour job.
4. **Smoke test:** initial loss as expected, one batch overfits, checkpoint resumes exactly.
5. **Pilot** on about one percent, then extrapolate.
6. **Run** with fixed seeds, pinned versions, logged configuration and regular atomic checkpoints.
7. **Evaluate** against the untuned model and the current system, on quality, regressions, safety and latency.
8. **Hand over** weights in safetensors with tokenizer, template, configuration, evaluation and reproduction command.

Agents: `ai-model-training-engineer` runs it, `deep-learning-architect` changes the network, `ml-research-scientist` owns the metric, and `mlops-engineer` takes delivery. Read current docs for the training libraries, because their interfaces change often.
