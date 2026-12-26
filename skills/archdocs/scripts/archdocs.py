"""Old path for arch-docs, kept until the next fieldkit release. Runs ../arch-docs/scripts/arch-docs.py with the same arguments."""
import runpy
import sys
from pathlib import Path

NEW = Path(__file__).resolve().parents[2] / "arch-docs" / "scripts" / "arch-docs.py"
if not NEW.exists():
    sys.exit(f"archdocs is now arch-docs, and arch-docs was not found at {NEW}. Install the arch-docs skill.")
print("archdocs is now arch-docs. This old path goes away in the next release.", file=sys.stderr)
sys.argv[0] = str(NEW)
runpy.run_path(str(NEW), run_name="__main__")
