"""Run explicitly against local Compose. Leaves one submitted example for the committee."""

import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import httpx


def race(send: Callable[[int], httpx.Response]) -> list[httpx.Response]:
    barrier = Barrier(2, timeout=5)

    def run(index: int) -> httpx.Response:
        barrier.wait()
        return send(index)

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(run, [0, 1]))


def main() -> None:
    root = "/v1/applications"
    base = "http://127.0.0.1:" + str(int(os.getenv("WEB_PORT", "8080")))
    with httpx.Client(base_url=base, timeout=10) as client:
        for path in ("/openapi.json", "/core/openapi.json"):
            assert client.get(path).json()["paths"]
        assert client.get("/internal/v1/selection-events").status_code == 404
        token = (
            client.post(
                "/core/login",
                json={
                    "login": "ivan",
                    "password": os.getenv("DEMO_PASSWORD", "demo-talks"),
                },
            )
            .raise_for_status()
            .json()["token"]
        )
        client.headers.update({"Authorization": "Bearer " + token})
        key = str(uuid4())
        body = {
            "editionId": "siberia",
            "content": {
                "title": "Гонки запросов в PostgreSQL",
                "abstract": "От воспроизведения потерянного обновления до проверки версии строки.",
                "audience": "Разработчики серверных приложений",
                "benefit": "Составим тест двух одновременных запросов к API.",
                "format": "Доклад",
                "duration": 30,
                "language": "Русский",
                "publicDescription": "Покажу, как обнаружить потерянные обновления и защитить данные.",
            },
        }
        results = race(
            lambda _: client.post(root, headers={"Idempotency-Key": key}, json=body)
        )
        first, second = [response.raise_for_status().json() for response in results]
        assert first == second and first["version"] == 1
        path = root + "/" + first["id"]
        results = race(
            lambda index: client.patch(
                path + "/draft",
                headers={"If-Match": '"1"', "Idempotency-Key": str(uuid4())},
                json={"duration": [30, 45][index]},
            )
        )
        assert sorted(response.status_code for response in results) == [200, 412], (
            results
        )
        stored = client.get(path).raise_for_status()
        assert stored.headers["ETag"] == '"2"'
        assert stored.json()["content"]["duration"] == [30, 45][results[1].is_success]
        result = (
            client.post(
                path + "/submit",
                headers={
                    "If-Match": stored.headers["ETag"],
                    "Idempotency-Key": str(uuid4()),
                },
                json={},
            )
            .raise_for_status()
            .json()
        )
        assert result["status"] == "submitted"
        client.post("/core/logout").raise_for_status()
        assert client.get(path).status_code == 401
        print(
            "OK · одна заявка, одна сохранённая правка, один конфликт 412 ·",
            first["id"],
        )


if __name__ == "__main__":
    main()
