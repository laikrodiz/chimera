---
id: R-UNIQUE
type: rule
title: Each module plays exactly once
summary: A bundle sequence contains each defined module once, with no unknown identifiers.
status: active
owner: ana
authority: Fictional product owner (ana)
source: Synthetic project brief, playback requirement
---

# Each module plays exactly once

Module identifiers are unique. The playback sequence contains every defined identifier exactly once. For modules `M-01` and `M-02`, `[M-01, M-02]` passes and `[M-01, M-01]` fails. Empty bundles fail.
