---
name: judge-panel
description: 'Runs three independent judges, combines their scores, improves the weakest points and judges again. Use to judge, score, rate or critique a whole project.'
---

# Judge panel

1. **Fix the rules first.** Use the real criteria and weights if there is a competition, paper or client rubric. Otherwise use each judge's own five criteria, equally weighted. Do not change them after seeing a score.
2. **Prepare one packet,** the same for all: what the project claims, who it is for, main paths, and the pasted output of a fresh run of its tests, its main commands and any figure it claims, with screenshots of the main screens if it has any. The judges can read files and run tests, but cannot run the project, write scripts or start servers. Tell them so, and do it for them. Leave out earlier scores, your own opinion and hopes for the result, because they pull the judges' numbers.
3. **Start `technical-judge`, `product-judge` and `impact-judge` in one message,** so that they work at the same time and do not see each other.
4. **Combine.** One table: criterion, score, evidence. Give each judge's average and the overall average, without false precision. Where two judges contradict each other on a fact, check the fact yourself. Report a real difference of opinion instead of averaging it away.
5. **Choose at most five improvements** by points gained for effort. Put a false claim or a broken main path first, whatever it scores.
6. **Enhance.** If the user asked to improve the project, give each item to the specialist who owns it, using `orchestrate`. If they asked only for a verdict, show the list and offer to do it.
7. **Judge again** once the work is tested. Start new judges with a fresh packet and do not mention the first scores. Compare the two rounds yourself. Stop after two rounds, or when the gain is under one point.
8. **Report:** verdict in two sentences, the full table with every criterion of all three judges (before and after, if there were two rounds), what was improved, what still holds the project back, and the hardest question to expect with a truthful answer.

The scores are one AI panel's opinion and can change between runs. Never present them as an award, a user study or an official result.
