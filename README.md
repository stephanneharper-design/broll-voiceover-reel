# B-roll Voiceover Reel
### A Claude Code skill by Real.Self.Steph ([@real.self.steph](https://instagram.com/real.self.steph))

Film b-roll of your day, record what you want to say as a voice memo, type `/broll-voiceover-reel`, and Claude
edits the reel: every pause and false start taken out of your voiceover, your b-roll cut into short cinematic
shots that match what you're saying, a big title that appears word by word, and one-word captions timed to
your voice. You watch it, give notes, and it re-renders in about a minute.

## How to make one
1. B-roll your life on a tripod: getting ready, coffee, working, heading out.
2. Write out what you want to say.
3. Record it in Voice Memos (or any recorder).
4. Give Claude the voice memo and the b-roll folder and type `/broll-voiceover-reel`.
5. Watch the edit and give notes.

## Requirements
- A paid Claude plan (Pro or higher), with Claude Code on a Mac, Windows or Linux computer (get the desktop app at https://claude.com/download)
- ffmpeg and Python 3.10+ (the skill checks and gives you the exact install line if something is missing)

## Install
**Easiest:** open Claude Code and paste:
```
Install this skill for me: https://github.com/stephanneharper-design/broll-voiceover-reel
```

**Or download it:** grab [broll-voiceover-reel.zip](https://github.com/stephanneharper-design/broll-voiceover-reel/raw/main/broll-voiceover-reel.zip) and unzip it into your Claude skills folder so you get:
- Mac / Linux: `~/.claude/skills/broll-voiceover-reel/SKILL.md`
- Windows: `C:\Users\<you>\.claude\skills\broll-voiceover-reel\SKILL.md`

**Or in Terminal:**
```bash
git clone https://github.com/stephanneharper-design/broll-voiceover-reel "$HOME/.claude/skills/broll-voiceover-reel"
```

Then type `/broll-voiceover-reel`. The first run sets itself up (a couple of minutes, once).

## Use it
```
/broll-voiceover-reel my voice memo and b-roll folder are in downloads
/broll-voiceover-reel skip the clips where I'm eating
make the title "I'M 34 AND / I'M MOVING BACK / IN WITH MY / PARENTS" and end on the run
```

## Optional: the Advercase title font
The title looks best in Advercase by Indieground, which you get from them (free for personal use, licence
needed for commercial use). Put `Advercase-Regular.ttf` (or `.otf`) in the skill's `assets/fonts` folder and
the skill uses it. Without it, titles use the free Young Serif.

## Credits
Includes Inter and Young Serif (SIL Open Font License, licences in `assets/fonts`). Transcription by
[faster-whisper](https://github.com/SYSTRAN/faster-whisper).
