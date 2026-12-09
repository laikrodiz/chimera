---
id: T-CREATIVE
type: task
title: Review actual media and creative direction
summary: An editor reviews real videos after structural validation and records a decision.
status: proposed
owner: ana
mode: rigorous
outcome: An editorial decision based on the actual rendered modules.
implements: [PR-REVIEW]
depends_on: [T-VALIDATOR]
skills: [product/experience, verify/review]
out_of_scope: [Publishing or distributing the bundle]
acceptance:
- id: AC-1
  source: [R-AUDIO, R-FACTS]
  expect: The editor confirms audible sound and consistent facts after playing every rendered module.
  method: manual
  role: product-owner
- id: AC-2
  source: [D-ENDING-02]
  expect: The editor confirms the final question stays unresolved with understandable stakes.
  method: manual
  role: product-owner
---

# Review actual media and creative direction

Needs real media and T-VALIDATOR accepted first. Do not generate a passing review to complete the example.
