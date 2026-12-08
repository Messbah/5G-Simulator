"""Run every lesson example in order and save all plots to outputs/."""
import pathlib
import runpy
import sys
import time

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))

for script in sorted(here.glob("[0-9][0-9]_*.py")):
    print("=" * 70)
    print(script.name)
    print("=" * 70)
    start = time.time()
    runpy.run_path(str(script), run_name="__main__")
    print(f"[{time.time() - start:.1f}s]\n")
