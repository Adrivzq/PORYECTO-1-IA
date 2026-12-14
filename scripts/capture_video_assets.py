from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_screenshots import ARGS, URL, set_value, wait_results  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "video" / "assets"
FRAMES = 64


def save_stress_plan() -> None:
    """500 orders, half of them needing cold: the plan is requested from the API (the map cannot be rendered fast
    enough in headless software WebGL, so the video draws the fleet timetable from this data)."""
    import json
    import urllib.request

    def post(path: str, body: dict) -> dict:
        request = urllib.request.Request(URL + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(request, timeout=900))

    orders = post("/api/import", {"csv": (ROOT / "data" / "clean" / "BDIADelivery_prueba_500_mitad_frio.csv").read_text(encoding="utf-8-sig")})["orders"]
    plan = post("/api/plan", {"engine": "ortools", "n_orders": 500, "time_limit_s": 15, "orders": orders})
    slim = {"kpis": {k: v for k, v in plan["kpis"].items() if not isinstance(v, (list, dict))},
            "routes": [{"truck": r["truck"], "kind": r["truck_type"], "start": r["depart_h"], "duration": r["duration_h"]} for r in plan["routes"]]}
    (OUT / "uc3_plan.json").write_text(json.dumps(slim), encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sim").mkdir(exist_ok=True)
    if not (OUT / "uc3_plan.json").exists():
        save_stress_plan()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=ARGS)
        context = browser.new_context(viewport={"width": 1600, "height": 1000}, device_scale_factor=1, color_scheme="light")
        page = context.new_page()
        page.add_init_script("localStorage.setItem('theme','light')")
        page.goto(URL)
        page.wait_for_selector("#scenario-chips .chip", timeout=60000)
        page.wait_for_timeout(3000)

        skip_sim = len(list((OUT / "sim").glob("f*.jpg"))) >= FRAMES
        # 1) Truck simulation as stop motion: drive the clock slider by hand (100 orders, roads already cached)
        if not skip_sim:
            set_value(page, "#limit", 10)
            page.click("#run")
            wait_results(page)
            page.click(".route:nth-child(3) .route-top")
            page.wait_for_timeout(6000)
            for i in range(FRAMES):
                set_value(page, "#clock", int(i * 1000 / FRAMES * 0.62 + 40))
                page.wait_for_timeout(250)
                page.screenshot(path=str(OUT / "sim" / f"f{i:03d}.jpg"), type="jpeg", quality=82, timeout=120000)
                print("frame", i, flush=True)
            page.click("#back")
            page.wait_for_selector("#view-setup:not([hidden])")
            page.wait_for_timeout(1200)

        browser.close()


if __name__ == "__main__":
    main()
