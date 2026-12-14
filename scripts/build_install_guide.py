from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from docx_helpers import GRAY, INK, TEAL, Doc  # noqa: E402

TESTS = json.loads((ROOT / "docs" / "test_results.json").read_text(encoding="utf-8"))
REPO = "https://github.com/Adrivzq/PORYECTO-1-IA.git"


class GuideDoc(Doc):
    # Adds `inline code` (Consolas) to the **bold** markup supported by Doc
    def _runs(self, paragraph, text, bold=False, italic=False, size=None, color=None) -> None:
        from docx.shared import Pt
        for i, chunk in enumerate(text.split("**")):
            for j, part in enumerate(chunk.split("`")):
                if not part:
                    continue
                run = paragraph.add_run(part)
                run.bold = bold or i % 2 == 1
                run.italic = italic
                if j % 2 == 1:
                    run.font.name = "Consolas"
                    run.font.size = Pt((size or 10.5) - 0.8)
                elif size:
                    run.font.size = Pt(size)
                if color:
                    run.font.color.rgb = color


def code(d: Doc, text: str) -> None:
    # Monospaced block for commands and configuration files
    from docx.shared import Pt, RGBColor
    for line in text.strip("\n").split("\n"):
        paragraph = d.doc.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.left_indent = Pt(10)
        run = paragraph.add_run(line if line else " ")
        run.font.name = "Consolas"
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0x0E, 0x1A, 0x1F)
    d.p("", after=2)


def build() -> None:
    n_tests = len(TESTS["cases"])
    d = GuideDoc("IA Delivery · Install, deploy and use", "IA Delivery · Quick install, deployment and use guide", lang="en")
    d.p("IA Delivery", bold=True, size=26, color=TEAL, after=0)
    d.p("Install, deploy and use it in 10 minutes", bold=True, size=17, color=INK, after=2)
    d.p("A short guide for anyone who wants to run the route planner. Checked on Windows 11 with Python 3.12 in a clean virtual environment. "
        "For the full details see the Project Report and the User Manual.", size=9.5, color=GRAY, after=6)

    d.h1("1. What you need", page_break=False)
    d.bullets([
        "**Python 3.10 or newer** (3.12 is the version we tested) and **git**. About 300 MB of disk and 2 GB of free memory.",
        "A modern browser (Chrome, Edge or Firefox).",
        "Internet is **optional**: planning works offline. It is only used for the background map, the real-road drawing and the diesel price "
        "(without it the app draws straight lines and uses 1.50 €/l).",
    ])

    d.h1("2. Install and run", page_break=False)
    code(d, f'''git clone {REPO}
cd PORYECTO-1-IA
python -m venv .venv
.venv\\Scripts\\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python run.py''')
    d.p("Open **http://127.0.0.1:8000**. That is all: the database and the trained neural network are already in the repository. "
        "To check that it works, open `/api/health` (it must answer `{\"status\":\"ok\"}`) or `/docs` for the interactive API documentation.")
    d.p("If PowerShell refuses to run `activate`, run once `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.", size=9.5, color=GRAY)

    d.h1("3. Use it in five steps", page_break=False)
    d.p("The interface is in Spanish; the labels are quoted as they appear on screen.")
    d.bullets([
        "**Scenario.** Choose how many orders to plan (25 to 500), or press «Usar mis propios pedidos (CSV)» to paste or upload yours "
        "(the app offers a template and checks every line).",
        "**Fleet.** Leave «Flota con frío» on to let the model mix refrigerated and conventional trucks. Capacity, speed and cost per km have sensible defaults.",
        "**Expiry.** The «Frescura exigida» slider sets how much of the shelf life may be used before delivery (100 % = until the expiry date).",
        "**Engine.** «Automático» tries every engine and keeps the cheapest plan. Press **«Calcular rutas»**.",
        "**Results.** The blue card shows the **minimum number of trucks to buy**; below it the cost, the savings and the on-time deliveries. "
        "Click a route to see its stops, press «Flota» for the truck timetable, play the simulation at the bottom, or open «Comparar motores» and «Modelo IA».",
    ], numbered=True)

    d.h1("4. Settings (optional)", page_break=False)
    d.p("Set environment variables, or copy `.env.example` to `.env` and edit it:")
    d.table(["Variable", "Default", "Meaning"], [
        ["HOST / PORT", "127.0.0.1 / 8000", "Where the server listens. Use HOST=0.0.0.0 to allow other computers"],
        ["DB_PATH", "data/ia_delivery.db", "SQLite database with the orders, products and destinations"],
        ["CACHE_DIR", "data/", "Writable folder for the road and diesel-price caches"],
        ["OSRM_URL", "public OSRM server", "Routing server for real roads. Use your own for heavy use (the public one is rate limited)"],
    ], widths=[3.4, 4.2, 9.0], font=9)

    d.h1("5. Deploy it", page_break=False)
    d.callout("Before you expose it", "The prototype has **no login and no HTTPS**. Keep it on an internal network or put it behind a reverse proxy that adds both. "
              "Each plan uses one CPU core for up to the time limit you choose (3–60 s).", fill="FFF4E5", bar="F59E0B")
    d.p("**Option A · Docker** (the Dockerfile and docker-compose.yml are in the repository):")
    code(d, '''docker compose up --build -d       # then open http://localhost:8000
docker compose down''')
    d.p("Not tested: Docker is not installed on our development machine, so please run the health check after building.", size=9.5, color=GRAY)
    d.p("**Option B · A server without Docker.** Run several workers and keep them alive with your service manager:")
    code(d, '''uvicorn src.api:app --host 127.0.0.1 --port 8000 --workers 4

# /etc/systemd/system/ia-delivery.service  (then: sudo systemctl enable --now ia-delivery)
[Service]
WorkingDirectory=/opt/ia-delivery
ExecStart=/opt/ia-delivery/.venv/bin/uvicorn src.api:app --host 127.0.0.1 --port 8000 --workers 4
Restart=on-failure
[Install]
WantedBy=multi-user.target''')
    d.p("On Windows use a Task Scheduler task «At startup» running `python run.py`, or the NSSM service wrapper. "
        "For HTTPS put nginx or Caddy in front and forward to 127.0.0.1:8000 with a long timeout (`proxy_read_timeout 300s`), "
        "because a 500-order plan can take more than a minute.")

    d.h1("6. If something goes wrong", page_break=False)
    d.table(["Problem", "Fix"], [
        ["«address already in use» / error 10048", "Another program uses port 8000. Close it or start with another port: `PORT=8001 python run.py` (PowerShell: `$env:PORT=8001; python run.py`)"],
        ["pip: CERTIFICATE_VERIFY_FAILED", "A company proxy re-signs HTTPS. Use pip 24.2 or newer (it uses the system certificates), for example from another Python: `pip --python .venv\\Scripts\\python.exe install -r requirements.txt`"],
        ["«Red neuronal propia» is disabled («Modelo sin entrenar»)", "`models/neural_policy.npz` is missing: `git checkout models/neural_policy.npz`"],
        ["Straight lines instead of roads, or no background map", "No internet or the free map servers are busy. Plans are still valid; retry later or set `OSRM_URL`"],
        ["Old screen after an update", "Force a refresh with Ctrl+F5"],
        ["500-order plans are slow", "OR-Tools uses its full time limit: lower «Tiempo máximo OR-Tools» in the advanced options or choose the neural engine"],
    ], widths=[5.6, 11.0], font=9)

    d.h1("7. Handy commands", page_break=False)
    d.table(["Task", "Command"], [
        ["Update", "`git pull` then `pip install -r requirements.txt` and restart"],
        ["Run the tests", f"`pip install -r requirements-dev.txt` then `python -m pytest` ({n_tests} tests)"],
        ["Rebuild the database", "`python scripts/build_database.py`"],
        ["Retrain the neural network (optional: several hours and several GB of RAM)", "`python scripts/train_models.py` (add `--reuse-labels` to repeat only the training)"],
    ], widths=[6.6, 10.0], font=9)

    d.save(ROOT / "docs" / "Installation_and_Deployment_Guide_EN.docx")
    print("install guide written")


if __name__ == "__main__":
    build()
