from pathlib import Path
import sys


TESTS_DIR = Path(__file__).parent
TOOL_ROOT = TESTS_DIR.parent
for value in (str(TOOL_ROOT), str(TESTS_DIR)):
    if value not in sys.path:
        sys.path.insert(0, value)
