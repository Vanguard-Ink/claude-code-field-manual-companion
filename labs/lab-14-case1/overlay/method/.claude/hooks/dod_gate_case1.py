"""Use the shared gate once the planning turn has ended."""

import sys

from dod_gate import main
from hook_common import atomic, contained, project

if __name__ == "__main__":
    root = project()
    if (root / ".claude/gate-on").is_file():
        sys.exit(main(case=True))
    status = contained(root, "notes/dod-status.txt")
    if status.exists():
        atomic(status, 'ERROR\n{"detail":"gate marker lost"}\n')
        sys.exit(1)
