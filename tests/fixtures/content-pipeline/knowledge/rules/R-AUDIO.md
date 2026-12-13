---
id: R-AUDIO
type: rule
title: Audio is required
summary: Every video module must contain audible sound and declare audio presence.
status: active
owner: ana
critical: true
authority: Fictional product owner (ana)
source: Synthetic project brief, audio requirement
review_by: '2027-06-01'
---

# Audio is required

## Rule
Every module must contain audible sound. Its manifest must set `audio_present` to `true`; a missing field, `false` or another type fails.

## Verification boundary
An editor must listen to the media. A true flag does not prove sound exists.

## Examples
`audio_present: false` is rejected. `audio_present: true` satisfies only the declaration check.
