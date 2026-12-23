# Editing guide

Aim for a calm, clear engineering demo. If an effect draws attention to itself, remove it.

## Order of work

1. Record the final voiceover and place it on the timeline.
2. Fit the screen clips to the voice.
3. Add zooms, on-screen text and subtitles.
4. Add music last, at a low level.
5. Compare the result with "What the video may claim" in [storyboard.md](storyboard.md).

## Honest editing

- Cutting typing and waiting is fine. Don't show an answer that belongs to a different question.
- Don't add fake typing, "thinking" animations or invented log lines.
- Don't crop or blur the "Demo mode: no AI model connected" badge.
- If you speed up a clip, show a small "2×" label.
- Use a still image only for title cards and the diagram.

## Transitions

| Where | Use |
|---|---|
| Title card to Overview | Dissolve, 0.5 s |
| Between scenes | Straight cut, or a dissolve of up to 0.3 s |
| Inside the assistant take | Straight cuts only |
| Last scene to end card | Dissolve, 0.5 s |

## Zooms

Ease in and out over 0.4–0.6 s, hold for at least 2 s, and stay between 120% and 160%.

| Scene | Zoom to |
|---|---|
| 2 | The three cards |
| 4 | The open source, showing section, version and date |
| 5 | The two `get_leave_balance` log lines |
| 6 | The red `ALERT prompt_injection` line and the short node list |
| 6 | `[PHONE_REDACTED]` after the reload |
| 7 | The draft with **Confirm** and **Cancel** |
| 8 | The four test totals |

For emphasis, use one thin rounded outline in the app's blue. Avoid arrows and flashing.

## On-screen text

Use one clean font, such as Inter, which the app uses. White on dark navy, bottom left, for three to five seconds.

| Scene | Text |
|---|---|
| 1 | NEXUS AI: HR and IT helpdesk agent |
| 2 | Language model: rule-based stand-in. Claude integration written, not yet tested live |
| 3 | This recording uses the rule-based stand-in |
| 4 | Document search: PostgreSQL and pgvector |
| 5 | MCP: separate server, signed 60-second identity |
| 6 | Blocked before search and tools |
| 7 | Created only after confirmation |
| 8 | These results test the system, not a language model |
| 9 | Not yet verified: live Claude calls, Docker build |

Keep the scene 2 text up for at least five seconds.

## Title and end cards

- **Title, 4 s:** dark navy background, project name, "HR and IT helpdesk agent", your name.
- **End, 6 s:** project name, your name, repository link, email or LinkedIn. Use details you are happy to make public.
- A simple fade is enough. No logo animation.

## Subtitles

- Start from the script, then correct them to match what you actually said.
- One or two lines, up to about 42 characters each.
- Check these words, which automatic captions often get wrong: LangGraph, MCP, pgvector, FastAPI, Next.js, PostgreSQL, E105.
- Put subtitles at the bottom centre. Move on-screen text up if they overlap.
- Upload an `.srt` file if the platform allows it. Otherwise burn them in.

## Sound

- **Voice:** quiet room, microphone 15–20 cm away. Light noise reduction and compression. Aim for about −16 LUFS, with peaks under −1 dB.
- **Music:** slow, instrumental, no strong beat. Keep it 20–25 dB below the voice, or use it only on the title and end cards.
- **License:** use music you may publish, for example from YouTube Audio Library, and keep a note of the source.
- No sound effects for clicks or alerts.

## If it runs long

Cut in this order:

1. The pause before each answer.
2. Q2 (Mars travel), about 12 seconds.
3. The Support Tickets page, if the ticket number is already visible.
4. The scroll through `graph.py`.

Never cut the demo-mode explanation in scene 2 or the limits in scene 9.

## Export

- [ ] 1920×1080, 30 fps, H.264 MP4, 10–15 Mbps.
- [ ] Length is 5:00 or less, or whatever limit the internship sets.
- [ ] Watched once without sound: subtitles and log text are readable.
- [ ] Watched once on a phone.
- [ ] Someone else can say afterwards which parts were real and which were not verified.
