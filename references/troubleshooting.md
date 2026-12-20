# Troubleshooting

## Setup
- `python3` on Windows opens the Microsoft Store or says "Python was not found": use `python` or `py -3`.
- Something installed while Claude Code is open is not found: fully quit and reopen Claude Code.
- The first voiceover run downloads the Whisper speech model (small.en, about 0.5 GB) from huggingface.co. It
  needs internet once.
- Transcription fails with `unexpected keyword argument 'metadata_errors'`: run setup.py again (it pins PyAV).

## Voiceover
- Words cut off at the ends: the room is noisy, so quiet speech counts as silence. Run voiceover.py with
  `--noise -45dB`. Pauses left in: use `--noise -32dB`.
- A false start is still there: find its times in the ORIGINAL transcript and add them to `--drop`.
- A caption says the wrong word: fix `"w"` in words.json. Don't edit the times.

## Picture
- Grey, washed-out iPhone footage: it is HDR and this ffmpeg has no `zscale`. Install a full ffmpeg (Homebrew,
  winget Gyan.FFmpeg) or turn HDR video off on the phone.
- The same moment repeats inside a scene: its window is shorter than the scene. Widen `in`/`out` or move the
  scene's `end`.
- A subject is cut off in a horizontal clip: set `"x"` (0 = left, 1 = right) on that scene.

## Delivery
- Big files can fail to upload into chat: send the `-phone.mp4` copy and keep the full render on disk.
