"""Check public reachability, layout and touch controls without a local server."""
from playwright.sync_api import sync_playwright

ORIGIN = "https://br-weathered-hill-bikvdr5h-futurepathways.compute.c-5.ap-southeast-1.aws.neon.tech/"


def check_layout(page, path):
    response = page.goto(path, wait_until="load", timeout=60000)
    assert response.ok, (path, response.status)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
    assert page.locator(".guide-strip .ask-guide").is_visible()
    assert page.locator(".ask-guide").evaluate("el => getComputedStyle(el).position === 'static'")
    print(path, response.status, page.title())


with sync_playwright() as pw:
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
