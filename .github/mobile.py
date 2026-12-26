"""Check public reachability, layout and touch controls without a local server."""
import json
import os
import socket
from urllib.parse import urlsplit
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

ORIGIN = os.environ.get("PORTAL_URL", "https://future-pathways-kerala.netlify.app/")


def check_layout(page, path):
    response = page.goto(path, wait_until="load", timeout=60000)
    assert response.ok, (path, response.status)
    assert urlsplit(page.url).hostname == urlsplit(ORIGIN).hostname
    assert not page.locator('[src*="127.0.0.1"],[href*="localhost"]').count()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
    assert page.locator(".guide-strip .ask-guide").is_visible()
    assert page.locator(".ask-guide").evaluate("el => getComputedStyle(el).position === 'static'")
    print(path, response.status, page.title())


def check_reachability(origin):
    host = urlsplit(origin).hostname
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    assert addresses, host
    print("DNS resolved", host, sorted({r[4][0] for r in addresses}), flush=True)
    with urlopen(origin + "health/", timeout=60) as response:
        assert response.status == 200
        assert response.url == origin + "health/"
        assert json.load(response)["status"] == "ok"
    print("HTTPS and database ready", flush=True)


check_reachability(ORIGIN)
with sync_playwright() as pw:
    desktop = pw.chromium.launch()
    laptop = desktop.new_page(base_url=ORIGIN, viewport={"width": 1366, "height": 768})
    assert laptop.goto("/", timeout=60000).ok
    assert laptop.locator("h1").filter(has_text="Class 12").is_visible()
    laptop.locator("nav a[href='/explore/']").click()
    laptop.locator("#subject").fill("BCA")
    assert laptop.locator(".school:visible").count() >= 2
    desktop.close()
    print("Desktop search passed", flush=True)
    for engine, device in [(pw.webkit, "iPhone 13"), (pw.chromium, "Pixel 5")]:
        print(device, flush=True)
        browser = engine.launch()
        page = browser.new_page(**pw.devices[device], base_url=ORIGIN)
        page.set_default_timeout(25000)
        check_layout(page, "/")
        page.locator(".ask-guide").tap()
        page.locator("#guide-chat textarea").tap()
        page.locator("#guide-chat [data-dismiss]").tap()
        page.set_viewport_size({"width": 320, "height": 640})
        check_layout(page, "/recommend/")
        page.select_option("select[name=stream]", "Commerce")
        page.select_option("select[name=district]", "Ernakulam")
        page.locator("main form button").first.tap()
        page.locator("#matches article").filter(has_text="BCA").first.locator("a.btn").tap()
        page.locator(".compare-school").nth(1).wait_for()
        for i in range(2):
            page.locator(".compare-school").nth(i).tap()
        page.locator("#compare").tap()
        assert page.locator(".school:visible").count() == 2
        check_layout(page, "/student/assessments/")
        assert page.locator("input[name=username]").is_visible()
        browser.close()
