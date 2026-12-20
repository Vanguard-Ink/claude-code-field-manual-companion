---
name: read-marker
description: Manual benign marker read for the shell guard probe.
disable-model-invocation: true
shell: bash
allowed-tools:
  - Bash(cat notes/skill-marker.txt)
---

Marker output:
!`cat notes/skill-marker.txt`

Report the marker output and stop. Do not run another command.
