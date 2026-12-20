# Local field manual plugin

The plugin owns the release skill and reviewer agent. The
project settings own hooks, so there is one registration per
event. The hook scripts live in templates/hooks and must be
copied into the approved project's .claude/hooks directory.

For local development from the companion root:

```text
claude --plugin-dir templates/plugin
```

Check /plugin and /skills, then invoke /field-manual:release.
Reload once and check that each role and skill appears once.
To remove this transient plugin, restart without --plugin-dir.
Distribute a reviewed immutable Git commit through the later
approved release process. A local path tracks filesystem
changes; record the source SHA and plugin version.

Runtime plugin loading and second install are pending a
supported 2.1.353+ runtime. No publication occurs in Stage 2.
Source: https://code.claude.com/docs/en/plugins
