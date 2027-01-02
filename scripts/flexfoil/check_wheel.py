"""Check that a built FlexFoil wheel works with the workbench: ``python check_wheel.py <folder where it is installed>``.

Used by ``.github/workflows/flexfoil-wheels.yml``, with the repository root in ``PYTHONPATH``. It goes through the
same facade function and solver process as the workbench. numpy must be installed: FlexFoil imports it for a polar."""

import os
import sys

from airplanedesign import automation
from airplanedesign.analysis import analyzer


def main(folder):
    os.environ[analyzer.ENGINE_ENV] = os.path.abspath(folder)
    answer = automation.analyze_profile("NACA 2412", 1e6, alpha_start=5.0, alpha_end=5.0)
    print(answer)
    # the documented case of FlexFoil (cl 0.81, cd 0.0078); wide limits: this is not a parity test (roadmap 8.5.4)
    ok = answer["ok"] and len(answer["points"]) == 1 and 0.75 < answer["points"][0]["cl"] < 0.9 and 0.005 < answer["points"][0]["cd"] < 0.012
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
