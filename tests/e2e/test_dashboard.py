"""Browser tests: the real dashboard in a real browser against a real API and warehouse.

Needs (once):   pip install playwright pytest-playwright   and   playwright install chromium
and a built dashboard (dashboard/dist). Skipped, not failed, when any of these is missing.
Run:            python -m pytest -q tests/e2e
"""

import json
import socket
import threading
import time
from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("fastapi")
sync_api = pytest.importorskip("playwright.sync_api")
pytest.importorskip("jwt")
from idp_stub import CLIENT, Idp  # noqa: E402

DIST = Path(__file__).resolve().parents[2] / "dashboard" / "dist"
pytestmark = pytest.mark.skipif(not (DIST / "index.html").exists(), reason="dashboard/dist is not built")

ADMIN = ("ada", "admin-password-1")
VIEWER = ("vera", "viewer-password-1")


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    import uvicorn

    from voicesageai import pipeline
    from voicesageai.api import create_app
    from voicesageai.generator.cli import write
    from voicesageai.generator.config import GeneratorConfig
    from voicesageai.nlp.annotate import make_annotations
    from voicesageai.ops import users as um

    feed = tmp_path_factory.mktemp("feed")
    write(GeneratorConfig(scale="default", seed=42, dirty_rate=0.02), feed)
    out = tmp_path_factory.mktemp("out")
    (out / "annotations").mkdir()
    labels = pd.read_csv(feed / "ground_truth" / "feedback_labels.csv")
    make_annotations(labels, n=4000, noise=0.04, seed=42).to_csv(out / "annotations" / "annotations.csv", index=False)
    pipeline.run(feed / "raw", out, feed / "ground_truth", engine="sqlite", run_id="e2e")
    uf = out / "users.json"
    um.create_user(uf, ADMIN[0], "admin", ADMIN[1])
    um.create_user(uf, VIEWER[0], "viewer", VIEWER[1])
    um.set_email(uf, ADMIN[0], "ada@example.com")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    idp = Idp()
    idp.auto_email = "ada@example.com"
    (out / "sso.json").write_text(
        json.dumps(
            {"issuer": idp.url, "client_id": CLIENT, "redirect_uri": f"http://127.0.0.1:{port}/api/v1/sso/callback"}
        ),
        encoding="utf-8",
    )
    app = create_app(out / "warehouse.sqlite", users_path=uf, keys_path=out / "none.json", audit_path=out / "audit.log",
                     static_dir=DIST, warm=False, sso_path=out / "sso.json", sessions_path=out / "sessions.db")  # fmt: skip
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.1)
    assert srv.started, "server did not start"
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    t.join(timeout=10)


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # browser not installed
            pytest.skip(f"chromium is not available: {e}")
        yield b
        b.close()


@pytest.fixture
def page(browser):
    ctx = browser.new_context(viewport={"width": 1366, "height": 850})
    pg = ctx.new_page()
    pg.problems = []
    pg.on("pageerror", lambda e: pg.problems.append(f"js error: {e}"))
    pg.on(
        "console",
        lambda m: pg.problems.append(f"console: {m.text}") if m.type == "error" and "401" not in m.text else None,
    )
    yield pg
    ctx.close()


def sign_in(page, base, who=ADMIN):
    page.goto(base)
    page.locator("#u").fill(who[0])
    page.locator("#p").fill(who[1])
    page.get_by_role("button", name="Sign in").click()
    sync_api.expect(page.locator("nav.nav")).to_be_visible(timeout=20000)


def go(page, label):
    page.locator("nav.nav").get_by_role("button", name=label, exact=True).click()
    sync_api.expect(page.locator("h1").first).to_contain_text(label, timeout=20000)


def test_wrong_password_is_refused_with_a_message(page, server):
    page.goto(server)
    page.locator("#u").fill(ADMIN[0])
    page.locator("#p").fill("not-the-password")
    page.get_by_role("button", name="Sign in").click()
    sync_api.expect(page.get_by_text("Wrong user name or password", exact=False)).to_be_visible(timeout=10000)
    assert page.locator("nav.nav").count() == 0


def test_sign_in_shows_overview_and_survives_reload(page, server):
    sign_in(page, server)
    sync_api.expect(page.locator("h1").first).to_contain_text("Overview")
    page.reload()
    sync_api.expect(page.locator("nav.nav")).to_be_visible(timeout=20000)  # still signed in
    assert not page.problems, page.problems


@pytest.mark.parametrize(
    "label", ["Priorities", "Themes", "Alerts", "Segments", "Voices", "Issues", "Decisions", "Ask", "KPIs"]
)
def test_every_page_opens_without_errors(page, server, label):
    sign_in(page, server)
    go(page, label)
    page.wait_for_load_state("networkidle")
    assert page.get_by_text("Something went wrong").count() == 0
    assert not page.problems, page.problems


def test_ask_page_answers_a_question_with_its_source(page, server):
    sign_in(page, server)
    go(page, "Ask")
    page.get_by_role("button", name="What should we fix first?").click()
    sync_api.expect(page.get_by_text("Understood as:")).to_be_visible(timeout=20000)
    sync_api.expect(page.get_by_text("Source: priority_scores")).to_be_visible()
    page.get_by_label("Your question").fill("how many mention refunds in the last 3 months")
    page.get_by_role("main").get_by_role("button", name="Ask", exact=True).click()
    sync_api.expect(page.get_by_text("Source: theme_monthly")).to_be_visible(timeout=20000)
    page.get_by_label("Your question").fill("asdf qwer")
    page.get_by_role("main").get_by_role("button", name="Ask", exact=True).click()
    sync_api.expect(page.get_by_text("I could not tell what you want to know")).to_be_visible(timeout=20000)
    assert not page.problems, page.problems


def test_whatif_slider_changes_the_recovered_revenue(page, server):
    sign_in(page, server)
    go(page, "Decisions")
    box = page.get_by_text("Revenue recovered per year").locator("xpath=following-sibling::b[1]")
    sync_api.expect(box).to_be_visible(timeout=20000)
    before = box.inner_text()
    slider = page.locator("input[type=range]").first
    slider.fill("1")
    sync_api.expect(box).not_to_have_text(before, timeout=20000)


def test_a_viewer_does_not_see_administration(page, server):
    sign_in(page, server, VIEWER)
    nav = page.locator("nav.nav")
    assert nav.get_by_role("button", name="Users", exact=True).count() == 0
    assert nav.get_by_role("button", name="Health", exact=True).count() == 0
    sync_api.expect(nav.get_by_role("button", name="Overview", exact=True)).to_be_visible()


def test_phone_layout_has_a_menu_button_and_no_sideways_scroll(browser, server):
    ctx = browser.new_context(viewport={"width": 390, "height": 800})
    pg = ctx.new_page()
    sign_in(pg, server)
    sync_api.expect(pg.get_by_label("Open menu")).to_be_visible()
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    ctx.close()


def test_single_sign_on_signs_in_through_the_identity_provider(page, server):
    page.goto(server)
    page.get_by_role("link", name="Sign in with single sign-on").click()
    sync_api.expect(page.locator("nav.nav")).to_be_visible(timeout=20000)
    assert "sso_token" not in page.url  # the token is removed from the address bar at once
    assert page.get_by_text("ada", exact=False).count() > 0
    assert not page.problems, page.problems
