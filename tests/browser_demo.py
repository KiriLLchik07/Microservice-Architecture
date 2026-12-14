"""Run a fresh isolated Compose project on ports 18080/18025, then remove only its test data."""

import os
import subprocess
import time
from pathlib import Path
from uuid import uuid4

import httpx
from playwright.sync_api import expect, sync_playwright

URL = "http://localhost:18080"
TITLE = "Как не потерять событие между двумя сервисами"


def click(page, name):
    page.get_by_role("button", name=name, exact=True).click()


def login(browser, role):
    page = browser.new_page(viewport={"width": 1360, "height": 850})
    page.set_default_timeout(10000)
    page.goto(URL)
    click(page, role)
    click(page, "Войти в кабинет")
    page.get_by_role("button", name="Выйти").wait_for()
    return page


def detail(page):
    page.get_by_role("button", name=TITLE).click()
    page.locator("h1").filter(has_text=TITLE).wait_for()


def check_mobile(page):
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def scenario(browser):
    speaker = login(browser, "Спикер")
    click(speaker, "Новая заявка")
    check_mobile(speaker)
    for label, value in [
        ("Название доклада", TITLE),
        (
            "Тезисы",
            "Разберём отказы после записи в БД, повторную доставку и гонки двух воркеров.",
        ),
        (
            "Польза для слушателей",
            "Научатся проверять гарантии доставки на примере PostgreSQL.",
        ),
        ("Аудитория", "Разработчики на Python"),
        (
            "Описание для программы",
            "Практический разбор transactional outbox на Python и PostgreSQL.",
        ),
        ("Материалы для ПК", "Покажу трассировку тестового стенда."),
    ]:
        speaker.get_by_label(label, exact=True).fill(value)
    speaker.locator("input[type=file]").set_input_files(
        {"name": "notes.txt", "mimeType": "text/plain", "buffer": b"private material"}
    )
    click(speaker, "Сохранить черновик")
    click(speaker, "Подать заявку")
    expect(speaker.locator(".tag.submitted")).to_be_visible()

    chair = login(browser, "Комитет")
    detail(chair)
    chair.get_by_label("Рецензент", exact=True).select_option("oleg")
    click(chair, "Назначить")
    chair.get_by_text("Олег Соколов · Назначен").wait_for()

    reviewer = login(browser, "Рецензент")
    detail(reviewer)
    with reviewer.expect_download() as downloaded:
        click(reviewer, "Скачать вложение ПК")
    assert downloaded.value.path().read_bytes() == b"private material"
    for label in ["Содержание", "Польза", "Новизна"]:
        reviewer.get_by_label(label, exact=True).select_option("5")
    rationale = "Полезная демонстрация повторной доставки."
    reviewer.get_by_placeholder("Обоснование").fill(rationale)
    click(reviewer, "Сохранить рецензию")
    reviewer.locator("p").filter(has_text=rationale).wait_for()

    click(chair, "Обновить")
    chair.get_by_text(rationale).wait_for()
    chair.get_by_placeholder("Обратная связь спикеру").fill(
        "Ждём доклад на конференции. Подтвердите участие."
    )
    click(chair, "Принять")
    expect(chair.locator(".tag.accepted")).to_be_visible()
    click(speaker, "Обновить")
    click(speaker, "Подтвердить участие")
    expect(speaker.locator(".tag.confirmed")).to_be_visible()
    expect(speaker.locator("body")).not_to_contain_text(rationale)

    organizer = login(browser, "Организатор")
    for _ in range(15):
        if organizer.get_by_role("heading", name=TITLE).count():
            break
        time.sleep(1)
        click(organizer, "Обновить")
    organizer.locator("input[name=slot]").fill("2027-05-30T14:00")
    click(organizer, "Назначить время")
    expect(organizer.get_by_role("alert")).to_contain_text("Сохранено")
    assert not httpx.get(URL + "/core/program/siberia").json()["talks"]
    organizer.once("dialog", lambda d: d.accept())
    with organizer.expect_response("**/siberia/publish") as result:
        click(organizer, "Опубликовать программу")
    assert result.value.ok
    guest = browser.new_page()
    guest.goto(URL)
    click(guest, "Открыть программу без входа")
    guest.get_by_role("heading", name=TITLE).wait_for()
    check_mobile(guest)
    public = httpx.get(URL + "/core/program/siberia").json()["talks"]
    assert len(public) == 1 and public[0]["title"] == TITLE
    assert "трассировку" not in str(public)
    for _ in range(15):
        if httpx.get("http://localhost:18025/api/v1/messages").json()["total"] == 4:
            print(
                "OK · заявка, вложение, рецензия, решение, подтверждение, программа, 4 письма"
            )
            return
        time.sleep(1)
    raise AssertionError("Проверьте доставку писем")


def main():
    project = "tribuna-test-" + uuid4().hex[:12]

    def compose(*args):
        subprocess.run(
            ["docker", "compose", "-p", project, *args],
            cwd=Path(__file__).resolve().parents[1],
            env={
                **os.environ,
                "WEB_PORT": "18080",
                "MAIL_PORT": "18025",
                "DEMO_PASSWORD": "demo-talks",
            },
            check=True,
        )

    try:
        compose("up", "-d", "--build", "--wait")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            scenario(browser)
            browser.close()
    finally:
        compose("down", "--volumes", "--rmi", "local")


if __name__ == "__main__":
    main()
