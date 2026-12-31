---
name: quantum-research
description: 'Workflow for quantum algorithm research and hybrid quantum-classical experiments with classical baselines and resource estimates. Use for quantum computing, QAOA, amplitude estimation, quantum ML or optimisation.'
---

# Quantum research

1. **Problem first.** Write the mathematical problem, input size and accuracy needed.
2. **Best classical method.** Solve it classically and record time and quality. This is the bar.
3. **Where could an advantage come from?** Name the known speed-up, its assumptions, and the cost of loading data and reading results.
4. **Formulate** the Hamiltonian, oracle or circuit. Check by brute force on the smallest instances, including bit order.
5. **Simulate** ideal, then with a stated noise model. Save seeds, shots, depth, qubits and optimiser settings.
6. **Compare** at equal quality and equal total time, including classical optimisation. Include random sampling as a control.
7. **Estimate resources** at useful size: logical qubits, gate counts, and error-correction overhead with its assumptions.
8. **Conclude** in plain words: useful now, plausible later with stated conditions, or no benefit found.

Agents: `quantum-quantitative-finance-researcher` for finance, `quantum-cybersecurity-researcher` for attacks, `mathematical-modelling-researcher` for general algorithms and proofs. Add `research-validation-specialist` before any claim. Label each result as simulator, noisy simulator or hardware. Paid hardware jobs need approval.
