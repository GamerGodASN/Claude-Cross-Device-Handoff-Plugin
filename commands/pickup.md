---
description: Show the command to resume the latest synced session for this project on this machine
allowed-tools: Bash
---

The user wants to pick up a session that was handed off from their other laptop.

Note: a new `claude` process cannot be launched from inside this running session,
so resuming itself must happen in a normal terminal. Help the user by showing the
exact command.

Run this and show the output verbatim (it prints the most recent session id for
the current project directory without resuming anything):

```
"${CLAUDE_PLUGIN_ROOT}/bin/claude-handoff" --no-wait
```

Then tell the user: open a normal terminal in this same project directory and run
`claude-pickup` (which waits for Syncthing to finish, then resumes), or paste the
`claude --resume …` line the script printed. If nothing was found, the transcript
may not have synced yet — wait a few seconds and retry.
