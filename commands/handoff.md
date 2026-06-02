---
description: Prep a cross-device handoff — show how to continue THIS chat on your other laptop
allowed-tools: Bash
---

The user wants to continue this exact Claude Code session on their other laptop.

Run this command and show the user its output verbatim:

```
"${CLAUDE_PLUGIN_ROOT}/bin/claude-handoff" --no-wait
```

Then explain, concisely, the reliable handoff sequence (do not paraphrase the
session id — only use what the script printed):

1. Type `/exit` here so the final messages are flushed to disk.
2. In this same terminal, run `claude-handoff` (no flag). It waits until the other
   laptop has actually pulled the session over Syncthing, then reprints the
   `claude --resume …` command.
3. On the other laptop, `cd` to the same project directory and run `claude-pickup`
   (or paste the printed `claude --resume …`).

If the script reported that no session was found, tell the user to make sure they
launched Claude Code from inside this project directory.
