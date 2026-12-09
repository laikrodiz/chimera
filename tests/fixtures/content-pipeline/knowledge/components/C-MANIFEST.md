---
id: C-MANIFEST
type: component
title: Manifest validator
summary: A deterministic function reports violations in a submitted manifest.
status: active
owner: mo
implements: [F-BUNDLE]
paths: [src/bundles.py]
---

# Manifest validator

## Contract
Input: an untrusted JSON value. Output: a list of readable structural errors; an empty list means the declared structure is valid. It mutates no files and calls no services.

## Boundary
Checks declarations only. It does not inspect media, judge quality or approve publication.
