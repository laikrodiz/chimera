---
id: F-BUNDLE
type: feature
title: Bundle readiness assessment
summary: Report structural manifest errors before a bundle reaches an editor.
status: active
owner: ana
belongs_to: [CAP-PRODUCTION]
constrained_by: [R-AUDIO, R-UNIQUE, R-FACTS]
related_to: [PR-REVIEW, D-ENDING-02]
---

# Bundle readiness assessment

## Behavior
Accept a manifest describing video modules, their playback order and shared story facts. Report structural errors before editorial handoff.

## Acceptance
A complete, consistent manifest passes. Missing declared audio, a repeated module or conflicting story facts fail.

## Limits
A passing manifest shows the declarations are consistent. It cannot show the media matches them.
