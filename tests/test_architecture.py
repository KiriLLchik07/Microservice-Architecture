"""Проверки структуры проекта без запуска серверов и подключения к базам."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = {"core", "mailer", "selection"}
PACKAGES = SERVICES | {"platform_storage", "shared"}


def imports(path: Path) -> set[str]:
    """Возвращает корневые пакеты внешних и абсолютных локальных импортов."""
    packages: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            packages.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            packages.add(node.module.split(".")[0])
    return packages


def test_services_do_not_import_each_other() -> None:
    for package in PACKAGES:
        forbidden = SERVICES - {package}
        if package in {"shared", "selection"}:
            forbidden.add("platform_storage")
        for path in (ROOT / package).rglob("*.py"):
            assert not imports(path) & forbidden, path


def test_domain_and_http_boundaries() -> None:
    for path in (ROOT / "selection/domain").glob("*.py"):
        assert not imports(path) & {"fastapi", "sqlalchemy", "httpx", "redis"}, path
    routes = [*(ROOT / "core").glob("*/api.py"), *(ROOT / "selection/api").glob("*.py")]
    for path in routes:
        assert not imports(path) & {"platform_storage", "sqlalchemy", "redis"}, path


def test_descriptive_variable_names() -> None:
    """Проверяет параметры и присваивания. Символ _ обозначает неиспользуемое значение."""
    violations: list[str] = []
    for package in PACKAGES | {"tests"}:
        for path in (ROOT / package).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.arg):
                    name = node.arg
                elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                    name = node.id
                elif isinstance(node, ast.ExceptHandler) and node.name:
                    name = node.name
                else:
                    continue
                if len(name) == 1 and name != "_":
                    violations.append(f"{path.relative_to(ROOT)}:{node.lineno} {name}")
    assert not violations, "\n".join(sorted(violations))
