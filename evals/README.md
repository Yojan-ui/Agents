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
