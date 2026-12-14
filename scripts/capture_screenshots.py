from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
ONLY = sys.argv[2:]  # optional name prefixes, e.g. "04" to refresh a single screenshot
ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


SAMPLE_CSV = """pedido;fecha;destino;producto;cantidad
A1;2026-11-25;Sevilla;Leche Entera 1;4000
A1;2026-11-25;Sevilla;Fuet Extra 3;900
A2;2026-11-25;Madrid;Queso Semicurado 2;5000
A3;2026-11-26;Valencia;Yogur Natural 720;3000
A4;2026-11-26;Zaragoza;Leche Entera 1;2500
"""


def set_value(page: Page, selector: str, value) -> None:
    page.evaluate(
        """([sel, val]) => { const el = document.querySelector(sel);
            if (el.type === 'checkbox') { el.checked = val; el.dispatchEvent(new Event('change', {bubbles: true})); }
            else { el.value = val; el.dispatchEvent(new Event('input', {bubbles: true})); } }""",
        [selector, value],
    )


def wait_results(page: Page) -> None:
    page.wait_for_selector("#view-results:not([hidden])", timeout=180000)
    page.wait_for_function("document.querySelector('#roads-label').textContent.trim() === 'Calles reales'", timeout=600000)
    page.wait_for_timeout(2500)


def shot(page: Page, name: str) -> None:
    if ONLY and not name.startswith(tuple(ONLY)):
        return
    page.screenshot(path=str(OUT / name), timeout=180000)
    print("saved", name)


def back_to_setup(page: Page) -> None:
    page.click("#back")
    page.wait_for_selector("#view-setup:not([hidden])")
    page.wait_for_timeout(1200)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=ARGS)
        context = browser.new_context(viewport={"width": 1600, "height": 1000}, device_scale_factor=1,
                                      color_scheme="light")
        page = context.new_page()
        page.add_init_script("localStorage.setItem('theme','light')")
        page.goto(URL)
        page.wait_for_selector("#scenario-chips .chip", timeout=60000)
        page.wait_for_timeout(4000)
        shot(page, "01_escenario.png")

        set_value(page, "#limit", 12)
        page.click("#run")
        wait_results(page)
        shot(page, "02_resultados.png")

        page.click(".route:nth-child(3) .route-top")
        page.wait_for_timeout(1500)
        page.wait_for_timeout(5000)
        shot(page, "03_ruta_calles_reales.png")

        page.click("#btn-fleet")
        page.wait_for_timeout(1200)
        shot(page, "04_flota_gantt.png")
        page.click("#sheet-close")

        set_value(page, "#clock", 330)
        page.wait_for_timeout(1500)
        shot(page, "05_simulacion_camiones.png")

        page.add_style_tag(content="*{backdrop-filter:none !important;-webkit-backdrop-filter:none !important}")
        page.click("#btn-compare")
        page.wait_for_selector(".cmp", timeout=240000)
        page.wait_for_timeout(800)
        shot(page, "06_comparativa_motores.png")
        page.click("#modal-close")

        page.click("#btn-models")
        page.wait_for_selector(".stat-grid", timeout=20000)
        page.wait_for_timeout(800)
        shot(page, "07_modelo_ia.png")
        page.click("#modal-close")

        page.click("#btn-theme")
        page.wait_for_timeout(2500)
        page.click(".route:nth-child(5) .route-top")
        page.wait_for_timeout(2500)
        shot(page, "08_tema_oscuro.png")
        page.click("#btn-theme")
        page.wait_for_timeout(2500)

        back_to_setup(page)
        page.click("#engines [data-engine='neural']")
        page.click("#run")
        wait_results(page)
        shot(page, "09_red_neuronal.png")

        back_to_setup(page)
        set_value(page, "#fresh", 20)
        page.wait_for_timeout(1500)
        page.click("#run")
        wait_results(page)
        shot(page, "10_frescura_estricta.png")

        back_to_setup(page)
        set_value(page, "#fresh", 100)
        set_value(page, "#refrigerated", False)
        page.wait_for_timeout(1500)
        page.click("#run")
        wait_results(page)
        shot(page, "11_flota_convencional.png")

        back_to_setup(page)
        set_value(page, "#refrigerated", True)
        set_value(page, "#literal", True)
        page.wait_for_timeout(2500)
        page.evaluate("document.querySelector('#view-setup .scroll').scrollTop = 0")
        page.wait_for_timeout(500)
        shot(page, "12_formula_literal.png")

        set_value(page, "#literal", False)
        page.click("#btn-custom")
        page.wait_for_selector("#import-text")
        page.fill("#import-text", SAMPLE_CSV + "A9;2026-11-26;Atlantida;Leche Entera 1;5\n")
        page.click("#import-go")
        page.wait_for_timeout(1200)
        shot(page, "13_pedidos_propios.png")
        browser.close()


if __name__ == "__main__":
    main()
