# The look, in detail

## Title (first seconds)
- Font: Advercase Regular if added to `assets/fonts/`, else Young Serif (free, included). Never bold.
- Capitals, centred on the screen (middle of the frame), every line fitted to 900 px wide
  (`"titleWidth"` in plan.json changes it).
- Line breaks make the rhythm. Short lines come out big, long lines small:
  - good: `I'M 34 AND` / `I'M MOVING BACK` / `IN WITH MY` / `PARENTS`
  - avoid: a lone `I'M` or `A` on a line (it becomes enormous)
- Words appear the instant they are spoken. The title is gone the moment the first caption starts.

## Captions (the rest of the reel)
- One word, lowercase, white, Inter Bold 66 px, centre at y 1010, soft dark shadow.
- `"captionSize"` and `"captionY"` in plan.json change them. Stay between y 300 and 1470.
- Punctuation is dropped on screen; numbers, `%` and currency signs stay.

## B-roll rhythm
- Chunks of at most 24 frames (0.8 s), cut from one shot per scene, evenly spread across the clean window.
- Scene changes on sentence starts, about every 4-7 s.

## Colour
- iPhone HDR (HLG) footage is tone-mapped to normal video (needs an ffmpeg with `zscale`; setup checks).
- House grade: `eq=contrast=1.10:brightness=0.031:saturation=1.32`. Set `"grade"` in plan.json to any ffmpeg
  filter, or `""` to leave the colour alone.
