---
id: T-GUIDE
type: task
title: Publish the customer onboarding guide
summary: Finish and verify the onboarding guide so new customers can complete a first project alone.
status: ready
owner: sam
mode: standard
outcome: A verified onboarding guide that a newcomer can follow, ready to publish to the help center.
implements: [C-GUIDE]
skills: [build/produce, verify/review, knowledge/maintain]
out_of_scope:
- Translating the guide
- Changing the refund terms
acceptance:
- id: AC-1
  source: [F-ONBOARD]
  expect: The guide has sections for getting started, a first project, refunds and getting help.
  method: automated
  check: guide-sections
- id: AC-2
  source: [R-REFUND]
  expect: The refund section contains the exact sentence from the terms of service.
  method: automated
  check: refund-statement
  sensitivity: refund-catches-omission
- id: AC-3
  source: [F-ONBOARD]
  expect: No placeholder text remains in any guide page.
  method: automated
  check: guide-clean
- id: AC-4
  source: [F-ONBOARD]
  expect: Every relative link in the guide points to a page that exists.
  method: automated
  check: guide-links
- id: AC-5
  source: [R-PLAIN]
  expect: The main page is between 150 and 1,200 words.
  method: automated
  check: guide-length
- id: AC-6
  source: [R-PLAIN]
  expect: A person new to the product followed the guide to a finished first project without help; notes are recorded.
  method: manual
  role: product-owner
  evidence: [evidence/walkthrough.md]
---

# Publish the customer onboarding guide

## Notes
The body is not part of the contract: edit freely.
