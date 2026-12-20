# Labs for the second edition

| Lab | Chapter | Folder | Independent grade |
|---|---|---|---|
| LAB-01 | 1 | lab-01-baseline | Manual rubric, baseline sheet |
| LAB-02 | 2 | lab-02-session-start | Rule probes |
| LAB-03 | 3 | lab-03-sessions | Manual comparison, task A test |
| LAB-04 | 4 | lab-04-compaction | grade.py |
| LAB-05 | 5 | lab-05-subagents | Manual rubric |
| LAB-06 | 6 | lab-06-legacy | grade.py (L3) |
| LAB-07 | 7, 8 | lab-07-done | grade.py |
| LAB-08 | 9 | lab-08-review | key/ oracles |
| LAB-09 | 10 | lab-09-skills | grade.py |
| LAB-10 | 11 | lab-10-loops | grade.py |
| LAB-11 | 12, 13 | lab-11-team | grade.py |
| LAB-12 | 14 | lab-12-headless | Structured output and CI |
| LAB-13 | 14, 15 | lab-13-governance | compare_otel.py, evalsuite.py |
| LAB-14 | 15 | lab-14-case1 | grade.py, validate_key.py |
| LAB-15 | 15 | lab-15-rollout | score_pilot.py |

## Every run

From the repository root, with test dependencies installed:

    python tools/new_run.py lab-07 prompt T01

Enter the printed workspace for the lab protocol. Save the final
message in the run directory, then run the independent grader from
the trusted checkout:

    python labs/lab-07-done/grade.py PATH_TO_RUN

Run directories default to repo/runs. Override with CCFM_RUNS.
No model call is required for workspace creation or grading.
Historical first-edition batch protocols remain under the v1.0 tag.
For Stage 2, local deterministic checks and live trial evidence are
separately reported in the verification report.

