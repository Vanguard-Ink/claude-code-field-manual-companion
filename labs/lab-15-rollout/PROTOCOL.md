# LAB-15: Team rollout pilot

Status: unrun. The sample records are synthetic fixtures only.

## Phase 1: Baseline

Choose a fixed task suite, developer pseudonyms, k independent trials
per person/task, and a frozen baseline commit. Record trial IDs, model,
effort, provider, permission mode and package digest before execution.

## Phase 2: Package and install

Freeze the versioned plugin, team and managed-style settings, CI,
telemetry and documented test dependencies. Verify file ownership and
effective policy on each actual target. Log the exact digest per variant.

## Phase 3: Pilot

Run both baseline and package variants for every developer, task and
trial. Use a fresh isolated workspace and an independent grader.
Record failed and invalid runs. Inspect privacy canaries and policy
denials, including any unexpected denial. Never expose personal data.

## Phase 4: Evaluation

Use score_pilot.py with the frozen plan and sanitized rows. Every
planned cell must be present once. Count pass^k by developer and task,
false-done events, invalid trials, unexpected denials, costs, wall time,
telemetry coverage and canary hits. The example plan uses illustrative
thresholds, which pilot owners must set before running real trials.

Stop and roll back to the preceding package on a canary hit, policy
breach, invalid or missing evidence, or threshold failure. A pilot
owner authorizes further rollout after reviewing exact receipts.

