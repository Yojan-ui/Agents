---
name: video-production
description: 'Makes videos, reels and Shorts from idea to finished file: trend, script, shots from Higgsfield or other generators, graphics, edit, check. Use when a video or its visuals must be produced or improved.'
---

# Video production

You lead. Start only the specialists whose output is missing. Each one you add costs a full context.

| What is missing | Who | Skip when |
|---|---|---|
| Topic, format or sound to ride | `trend-analyst` | The user gave the idea |
| Hook, words, shot list, caption | `video-scriptwriter` | A script exists, or the clip has no words |
| Shots that must be generated or composited | `vfx-artist` | The user has the footage |
| Cover, thumbnail, titles, logo, poster | `graphic-designer` | Plain captions are enough |
| Cutting, sound, captions, export | `video-editor` | Only an image or a script was asked for |

One item, such as "caption this clip" or "make a thumbnail", needs one specialist and none of the steps below.

1. **Brief.** One viewer, one message, one action, platform, length, language, footage and brand files at hand, credit limit. Ask one question at most, and state the rest as assumptions.
2. **Script before pictures.** Changing a line is free. Changing a shot costs credits.
3. **Price before making.** `vfx-artist` first returns the shot list with model, seconds and credits for each shot. Show the user the total and the balance, and wait for their yes. Agents cannot ask the user themselves, so this step is yours.
4. **Draft, then final.** Approve look and motion on one cheap draft per shot. Render the final only for shots that survive the rough cut. Graphics can run beside this step, because they own other files. In the desktop app, connectors can be out of an agent's reach. The agent then returns the exact calls, and you run them.
5. **Edit** in one pass from approved shots, script and graphics.
6. **Check the file:** `python3 ~/.claude/skills/video-production/scripts/video_check.py final.mp4 --for reels --sheet sheet.jpg`, then look at the sheet. Watch it once without sound and once without picture.
7. **Hand over:** the video, cover, caption text, sources and licences, credits spent, and the AI label the platform needs. Posting is the user's step unless they ask for it.
8. **Learn.** After two days ask for the platform's own numbers. Change one thing at a time: a weak start means a new first second, a drop in the middle means a cut there, few shares mean the idea needs work.

Work in `video/<slug>/` with `script.md`, `shots.csv`, `raw/`, `graphics/` and `final/`. Keep large files out of git.

Read only when needed: [references/platforms.md](references/platforms.md) for formats, ranking signals and AI-label rules, [references/generators.md](references/generators.md) for connecting and using Higgsfield, Runway, ElevenLabs and others.

Never promise views. No fake engagement, no copied clips, no real person's face or voice without their consent, and no claim in the video that is not true.
