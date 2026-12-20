---
name: broll-voiceover-reel
description: "Real.Self.Steph's b-roll + voiceover reel editor. Turns a voice memo (.m4a or any audio) and a folder of b-roll clips into a finished Instagram reel: pauses and false starts removed from the voiceover, cinematic b-roll in short cuts matched to what is said, a big fitted title that appears word by word, and one-word lowercase captions timed to the voice. Use for /broll-voiceover-reel, 'b-roll reel', 'voiceover reel', 'edit my voice memo over my b-roll'."
---

# /broll-voiceover-reel (by Real.Self.Steph)

A voice memo and a folder of b-roll in, a finished reel out, with no editor app. The person watches a phone copy
and gives notes; each round re-renders in about a minute.

`SK` = this skill's folder (the one holding this file), as a full path, usually
`~/.claude/skills/broll-voiceover-reel`. `references/style.md` shows the look; `references/troubleshooting.md`
covers known problems.

## The style (settled: apply it, don't ask about it)
- **Format:** 1080x1920, 30 fps, H.264 (crf 16) with AAC 192k, plus a 720p phone copy to send.
- **Title:** the first spoken line, in capitals, centred on screen. Every line is fitted to the SAME width, so
  short lines come out big and long ones small: aim for a big / small / big rhythm with the last line big, and
  never leave a 1-3 letter word alone on a line. Each word pops on the instant it is spoken (no fade, bounce or
  scale) and the whole title disappears the moment the first caption starts.
- **Captions:** ONE word at a time, lowercase, white, bold, about 66 px at y 1010 with a soft shadow. Smaller
  than you'd think. Instant pop-on. Every spoken word gets a caption, small ones too ("and", "a"); each holds
  until the next word starts (or 0.25 s past its end over a gap). The text must match what was said.
- **Voiceover:** every pause removed, false starts and repeated takes removed (keep the later take). Don't ask
  about cuts; say what you cut.
- **B-roll:** no clip on screen longer than 0.8 s. A scene is ONE continuous shot cut into chunks of at most
  0.8 s, sampled evenly across its clean window, then the reel moves to the next shot on a sentence start.
  Scenes run about 4-7 s. Cinematic, not frantic.
- **Colour:** iPhone HDR (HLG) is converted to normal video automatically, then a warm house grade
  (`eq=contrast=1.10:brightness=0.031:saturation=1.32`; set `"grade"` in plan.json to change it, `""` for none).
- **Safe zone:** nothing important above y 220 or below y 1470.

## Step 0: Setup (every run, a few seconds once done)
1. Run `python3 "SK/scripts/setup.py"` (if that fails try `python`, then `py -3` on Windows). Read the STATUS
   lines. A MISSING line ends with the exact install command for this computer: give it to the person and stop
   until the script prints READY.
2. Read `SK/.env.json`. `PY` = its `python` value. Run EVERY script below with `"PY"`, never a bare python. On
   Windows PowerShell put `&` in front: `& "PY" "SK/scripts/voiceover.py" ...`. One command per call, full paths
   in double quotes with forward slashes, no `~` in arguments.
3. The title uses Advercase when the person has put their own copy (`Advercase-Regular.ttf` or `.otf`) in
   `SK/assets/fonts/` (setup prints which font it found); otherwise the free Young Serif. Never use a Bold title.

## Workflow

### 1. Intake
Use the voiceover and b-roll the person names. Otherwise take the newest audio file (.m4a, .mp3, .wav, or a
video's sound) and the newest folder of clips in `~/Downloads`, and say which you picked. Make a project folder
`~/reels/<short-slug>/` (or where the person keeps reels). Originals are only read, never moved or changed.

### 2. Voiceover: tighten and time the words
```
"PY" "SK/scripts/voiceover.py" "<project>" "<voiceover file>" --prompt "<names and brand words said in it>"
```
Read the ORIGINAL transcript it prints. If a line was started and restarted, or said twice, run it again with
`--drop <start>-<end>` covering each earlier attempt (comma separated, original-file times). The second run is
quick. Then check `words.json` for misheard words (names, brand words, "subtly" heard as "suddenly") and fix the
`"w"` text only, never the times. `sentences.json` lists where each sentence starts: scene changes go there.

### 3. B-roll: look at every clip
```
"PY" "SK/scripts/broll.py" "<project>" "<b-roll folder or files>"
```
Read every sheet in `<project>/work/sheets/` (each frame is labelled with its time in the clip). For each clip
note its clean window: the action itself, steady and framed. Leave out set-up moments (walking to or from the
camera, reaching for or adjusting the phone), empty frames, and anything the person says to skip. Don't put a
getting-up shot right before a shot of the same moment from behind.

### 4. Plan: write `<project>/plan.json`
```json
{"slug": "moving-back-home",
 "title": ["I'M 34 AND", "I'M MOVING BACK", "IN WITH MY", "PARENTS"],
 "scenes": [
   {"end": 5.92, "clip": "b1", "in": 2.0, "out": 9.5},
   {"end": 11.40, "clip": "b4", "in": 0.8, "out": 7.0},
   {"clip": "b7", "in": 3.0, "out": 12.0}]}
```
- `title`: exactly the first spoken words, split into lines for the big / small / big rhythm. `[]` for none.
- `scenes`: in order. `end` is in voiceover time and sits on a sentence start; the last scene has no `end`.
  `in` / `out` is the clean window in that clip. A window longer than the scene is fine (chunks are sampled
  across it); shorter repeats footage, so avoid it. Add `"x"` / `"y"` (0-1) to move the crop off centre.
- Match each scene to what is being said, follow the story's natural order (for a morning routine: out of bed,
  getting ready, coffee, work, out the door), end on the final action, and keep filler shots like sunsets short.

Run `"PY" "SK/scripts/build.py" "<project>" --plan-only` and fix any WARNING it prints. Show the person the
plan as a short table (scene, time, what's on screen, line) and continue without waiting.

### 5. Build and check
```
"PY" "SK/scripts/build.py" "<project>"            # renders/<slug>-vN.mp4 and -vN-phone.mp4
"PY" "SK/scripts/check.py" "<project>"            # work/check.jpg: scene changes + caption moments
```
Look at `work/check.jpg`: title lines the same width and centred, one readable word per caption, no set-up
moments or empty frames at scene changes, nothing below y 1470. Use `--draft` for a quick timing check and
`--safe` to paint the unsafe areas red. Fix and build again; every build is a new version number.

### 6. Deliver
Send the phone copy. Say where the full render is, what you cut from the voiceover, and anything that needs the
person's call. Every version stays in `renders/`.

## Notes the person gives
Change only what was asked, then re-run from the earliest step it touches:
- a word or cut in the voiceover: voiceover.py (with `--drop`), then build
- a misheard caption: fix `"w"` in words.json, then build
- shots, order, title lines, crop: plan.json, then build

---
Made by Real.Self.Steph ([@real.self.steph](https://instagram.com/real.self.steph)).
