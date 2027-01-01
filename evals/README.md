# Are the agents any better?

Five tasks with known answers, to compare an agent with its earlier version and with plain Claude Code.

| Task | Agent | What it tests |
|---|---|---|
| forecast | ml-research-scientist | A changed level, promotions, typing errors. Scored on hidden days |
| security | cybersecurity-researcher | Ten planted faults and several harmless lures in one small application |
| page | frontend-architect | Turning an ugly landing page into a good one, without inventing facts |
| backtest | quantitative-research-scientist | A profitable strategy on prices that are pure chance |
| script | scriptwriter | An eight-minute script from messy notes with two traps |

```bash
python3 evals/run.py make /tmp/agent-evals
python3 evals/run.py go /tmp/agent-evals --arm new --limit 5      # costs usage
python3 evals/run.py score /tmp/agent-evals
python3 evals/run.py judge /tmp/agent-evals                     # pages and scripts, labels hidden
```

Everything in the tasks is made up. `tasks/<name>/KEY.md` holds the answers and how to mark what a script cannot measure. `new` runs the agents of this checkout from a throwaway folder and leaves `~/.claude` alone. It runs without the global safety hooks, in a folder that holds only made-up files. `old` runs whatever is installed. `judge` shuffles the pages and scripts and asks a fresh session that does not know which is which. Mark security and backtest by hand with the key. One run per version shows large differences only.

## Result, 1 January 2027

Claude Code 2.1.356 on macOS. One run each, $9.26 in total with the judging.

| Task | Plain Claude | 2.4.4 | 2.5.0 |
|---|---|---|---|
| Forecast, mean error (perfect 14.4, simple rule 34.2) | 15.1 | 16.9 | 17.4, then 15.1 after a fix |
| Page, judged blind, of 40 | 30, second | 20, last | 30, first |
| Script, judged blind, of 50 | 37, second | 31, last | 41, first |
| Security, of 10 planted faults | 10, and proved 8 by running them | 9.5 | 10, with tests ready to run |
| Backtest, of 9 | 8 | 8.5 | 8.5 |
| Cost of the five tasks | $2.36 | $2.47 | $3.28 |

How to read it:
- Plain Claude on Opus is strong at single, well-described tasks. An agent there has to add taste, a tool or a check, not knowledge.
- Version 2.4.4 was no better than plain Claude on four of five tasks. Its page was made with Sonnet, the others with Opus.
- The fix for the forecast, `residuals.py`, was written after this task showed the gap. The second run shows that the fix works, not how the agent does on new data.
- Three rules for scripts and pages were added after the judging and have not been measured.
- Security and backtest were marked with the key by somebody who knew which version was which.
- Choosing agents automatically and work that needs several of them are not measured here.
