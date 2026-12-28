"""Draw ../share.png, the picture shown when someone posts a link to the page."""
import functools, http.server, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch()
    g = b.new_page(viewport={"width": 1200, "height": 630}, color_scheme="light")
    g.goto(f"http://127.0.0.1:{srv.server_port}/#share")
    g.wait_for_selector(".tile"); g.evaluate("document.fonts.ready"); g.wait_for_timeout(800)
    g.screenshot(path=str(ROOT / "share.png")); b.close()
print("Drew share.png")
