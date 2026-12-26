"""Old path for doc-site, kept until the next fieldkit release. Runs ../doc-site/scripts/doc-site.py with the same arguments."""
import runpy
import sys
from pathlib import Path

NEW = Path(__file__).resolve().parents[2] / "doc-site" / "scripts" / "doc-site.py"
if not NEW.exists():
    sys.exit(f"docsite is now doc-site, and doc-site was not found at {NEW}. Install the doc-site skill.")
print("docsite is now doc-site. This old path goes away in the next release.", file=sys.stderr)
sys.argv[0] = str(NEW)
runpy.run_path(str(NEW), run_name="__main__")
