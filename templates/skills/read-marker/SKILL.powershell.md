---
name: read-marker
description: Manual benign marker read for the shell guard probe.
disable-model-invocation: true
shell: powershell
allowed-tools:
  - PowerShell(Get-Content -LiteralPath notes/skill-marker.txt)
---

Marker output:
!`Get-Content -LiteralPath notes/skill-marker.txt`

Report the marker output and stop. Do not run another command.
