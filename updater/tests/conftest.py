import sys
from pathlib import Path

UPDATER = Path(__file__).resolve().parents[1]
if str(UPDATER) not in sys.path:
    sys.path.insert(0, str(UPDATER))
