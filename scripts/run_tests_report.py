from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "docs" / "_build"
OUTPUT = ROOT / "docs" / "test_results.json"


def main() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    junit, cov = BUILD / "junit.xml", BUILD / "coverage.json"
    subprocess.run([sys.executable, "-m", "pytest", "-p", "no:warnings", f"--junitxml={junit}", "--cov=src",
                    f"--cov-report=json:{cov}"], cwd=ROOT, check=False)
    cases = []
    for case in ET.parse(junit).getroot().iter("testcase"):
        status = "passed"
        if case.find("failure") is not None or case.find("error") is not None:
            status = "failed"
        elif case.find("skipped") is not None:
            status = "skipped"
        cases.append({"file": case.get("classname"), "name": case.get("name"), "time": float(case.get("time")),
                      "status": status})
    coverage = json.loads(cov.read_text(encoding="utf-8"))
    modules = {name.replace("\\", "/"): data["summary"]["percent_covered"] for name, data in coverage["files"].items()}
    OUTPUT.write_text(json.dumps({
        "cases": cases, "coverage_total": coverage["totals"]["percent_covered"], "coverage_modules": modules,
    }, indent=1), encoding="utf-8")
    passed = sum(c["status"] == "passed" for c in cases)
    print(f"{passed}/{len(cases)} passed, coverage {coverage['totals']['percent_covered']:.1f}%")


if __name__ == "__main__":
    main()
