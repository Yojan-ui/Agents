# Video and image generators

Checked 1 January 2027. Models and prices change weekly, so read the live list before choosing.

## Connect
The user signs in once. Never ask for a password or key in chat.

| Service | Good for | How |
|---|---|---|
| Higgsfield | Many video and image models in one place, camera moves, motion transfer, product ads | In a terminal: `npm i -g @higgsfield/cli`, then `higgsfield auth login`. In the Claude app: custom connector `https://mcp.higgsfield.ai/mcp` ([steps](https://higgsfield.ai/mcp?tab=claude)) |
| Runway | Its own and other video models | Custom connector `https://mcp.runwayml.com/mcp` |
| ElevenLabs | Voice, music, sound effects, also images and video | Connector in the Claude app |
| Canva, Figma | Editable covers, thumbnails, brand kits | Connector in the Claude app |

The Higgsfield connector with seven tools (`models_list`, `balance`, `show_generations` and so on) is read-only and cannot generate. The full one comes from the steps above. If a service is missing, name the one that fits and give its steps. Do not install or sign up on your own.

Higgsfield in a terminal: `higgsfield model list`, `higgsfield account`, `higgsfield generate create <model> --prompt "..." --wait`, `higgsfield generate list --json`. Run `higgsfield <command> --help` for flags instead of guessing.

## Choose
1. Real footage beats generated footage for faces, products and anything the viewer must trust.
2. Fix the look with still images first. They cost far less than video. Then animate the approved still.
3. Match the model to the shot: speech and lip movement, a fixed start and end frame, several references for one character, or plain scenery.
4. Draft at the lowest size. Some models turn an approved draft into the final.

## Prompt a shot
Subject and its one action, setting, light, lens and camera move, pace, sound, in that order. One action and one camera move per shot. Describe motion, because the still already shows the rest. Put words on screen in the edit, not in the prompt. For continuity, reuse the same reference images and repeat the same description of character, clothes and light.

## Cost
Price depends on model, seconds, size and sound. On 10 December 2026 Higgsfield's own page gave 70 credits for ten seconds of Seedance 2.5 at 720p and 160 at 1080p. Read the live price before each batch. In the connector, `estimate_video_cost` and the other estimate tools give it. An estimate is free, while a repeated call is charged again, so check the job's state before retrying.

Save each result at once in `raw/` as `shot-03_v2.mp4`, and note prompt, model, seed, job number and credits in `shots.csv`.
