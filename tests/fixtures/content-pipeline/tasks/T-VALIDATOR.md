---
id: T-VALIDATOR
type: task
title: Validate structural bundle declarations
summary: Implement and verify manifest checks before editorial handoff.
status: ready
owner: mo
mode: standard
outcome: A deterministic manifest validator that passes the four declared acceptance cases.
implements: [C-MANIFEST]
skills: [build/implement, verify/tests, knowledge/maintain]
out_of_scope:
- Inspecting actual video or audio
- Creative approval or publication
acceptance:
- id: AC-1
  source: [F-BUNDLE]
  expect: A fixture with two unique modules, true audio declarations and matching facts yields no errors.
  method: automated
  check: bundle-valid
- id: AC-2
  source: [R-AUDIO]
  expect: The fixture declaring audio_present false for M-02 is rejected with an audio-related error.
  method: automated
  check: bundle-no-audio
  sensitivity: mutant-audio
- id: AC-3
  source: [R-UNIQUE]
  expect: The fixture repeating M-01 in its sequence is rejected with a sequence-related error.
  method: automated
  check: bundle-repeat
- id: AC-4
  source: [R-FACTS]
  expect: The fixture declaring protagonist Nora while the canonical protagonist is Mira is rejected.
  method: automated
  check: bundle-facts
---

# Validate structural bundle declarations

## Notes
The body is not part of the contract: edit freely. Record progress here or in `progress:`.
