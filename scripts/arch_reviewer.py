"""
arch_reviewer — статический анализатор staged diff'а для архитектурного ревью.
Не требует LLM, работает на чистом AST + правилах.

Использование:
  python arch_reviewer.py                    # ревью staged diff'а
  python arch_reviewer.py --dry-run          # показать проблемы без exit(1)
  python arch_reviewer.py --generate-arch-doc # сгенерировать ARCHITECTURE.md
"""

import ast
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Конфигурация
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SKIP_PARTS = (".venv", "venv", "__pycache__", "tests", "scripts", "utils-dev", "__init__")

# Паттерны для поиска в diff-файлах (что считается "тяжёлой" sync-операцией)
HEAVY_SYNC_PATTERNS = [
    "requests.",
    "time.sleep",
    "open(",
    "os.system",
    "subprocess.run",
    "json.dump",
    "json.load",
    "pickle.",
]

# Модули, которые считаются "тяжёлыми" для вызова в async-контексте
HEAVY_MODULES = {
    "requests",
    "subprocess",
    "time",
    "json",
    "pickle",
    "csv",
    "sqlite3",
    "shutil",
}


# ---------------------------------------------------------------------------
# AST-анализ
# ---------------------------------------------------------------------------

@dataclass
class SymbolInfo:
    name: str
    is_async: bool
    lineno: int
    methods: list = field(default_factory=list)


@dataclass
class AsyncCall:
    """Вызов, который может заблокировать event loop."""
    lineno: int
    func_name: str
    call_type: str  # "heavy_module", "open_file", "time_sleep", "requests"
    severity: str   # "high", "medium", "low"


@dataclass
class ReviewResult:
    approve: bool = True
    architecture_issues: list[str] = field(default_factory=list)
    performance_risks: list[str] = field(default_factory=list)
    best_practices: list[str] = field(default_factory=list)

    def add(self, category: str, message: str):
        if category == "architecture":
            self.architecture_issues.append(message)
        elif category == "performance":
            self.performance_risks.append(message)
        elif category == "best_practices":
            self.best_practices.append(message)
        if message:
            self.approve = False


def _is_heavy_call(call_node: ast.Call) -> Optional[AsyncCall]:
    """Проверяет, является ли вызов потенциально блокирующим."""
    func = call_node.func

    # requests.get(), requests.post(), ...
    if isinstance(func, ast.Attribute):
        if isinstance(func.value, ast.Name) and func.value.id in HEAVY_MODULES:
            return AsyncCall(
                lineno=call_node.lineno,
                func_name=f"{func.value.id}.{func.attr}()",
                call_type=f"heavy_module.{func.attr}",
                severity="high",
            )
        # time.sleep(), open()
        if func.attr == "sleep":
            return AsyncCall(call_node.lineno, "time.sleep()", "time_sleep", "high")
        if func.attr == "open" and isinstance(func.value, ast.Name) and func.value.id == "builtins":
            return AsyncCall(call_node.lineno, "open()", "open_file", "medium")

    # Прямые вызовы: subprocess.run(), json.dump(), ...
    if isinstance(func, ast.Name) and func.id in HEAVY_MODULES:
        return AsyncCall(
            call_node.lineno, f"{func.id}()", "heavy_module", "high",
        )

    return None


def _collect_async_calls(tree: ast.Module) -> list[AsyncCall]:
    """Собирает все потенциально блокирующие вызовы в AST."""
    calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            call = _is_heavy_call(node)
            if call:
                calls.append(call)
    return calls


def _is_inside_async(func_node: ast.AST, tree: ast.Module) -> bool:
    """Проверяет, находится ли узел внутри async def."""
    for parent in ast.walk(tree):
        if isinstance(parent, (ast.AsyncFunctionDef, ast.FunctionDef)):
            for node in ast.walk(parent):
                if node is func_node:
                    return isinstance(parent, ast.AsyncFunctionDef)
    return False


def analyze_file(filepath: Path, root: Path) -> list[str]:
    """Анализирует один файл, возвращает список найденных проблем."""
    problems = []
    try:
        source = filepath.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(filepath))
    except (SyntaxError, UnicodeDecodeError):
        return problems

    # Собираем все async-функции
    async_funcs = [
        n for n in ast.iter_child_nodes(tree)
        if isinstance(n, ast.AsyncFunctionDef)
    ]

    # Собираем все sync-функции
    sync_funcs = [
        n for n in ast.iter_child_nodes(tree)
        if isinstance(n, ast.FunctionDef)
    ]

    # Проверяем async-функции на наличие тяжёлых sync-вызовов
    for func in async_funcs:
        # Собираем все вызовы внутри этой async-функции
        heavy_calls = []
        for node in ast.walk(func):
            if isinstance(node, ast.Call):
                call = _is_heavy_call(node)
                if call:
                    heavy_calls.append(call)

        if heavy_calls:
            call_names = ", ".join(c.func_name for c in heavy_calls)
            problems.append(
                f"⚡ {filepath.relative_to(root)}:{func.lineno} — "
                f"async-функция содержит тяжёлые sync-вызовы: {call_names}. "
                f"Используй asyncio.to_thread() или асинхронные аналоги."
            )

    # Проверяем sync-функции на наличие asyncio-вызовов (неочевидная микс-антимодель)
    for func in sync_funcs:
        for node in ast.walk(func):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute):
                    if node.func.attr in ("create_task", "ensure_future", "to_thread"):
                        problems.append(
                            f"⚠ {filepath.relative_to(root)}:{func.lineno} — "
                            f"sync-функция использует asyncio-методы. "
                            f"Рассмотри конвертацию в async def."
                        )

    return problems


def build_repo_map(root: Path) -> list[str]:
    """Построить карту модулей проекта (классы, функции, async-методы)."""
    symbols = []
    for py_file in sorted(root.rglob("*.py")):
        if any(p in py_file.parts for p in SKIP_PARTS):
            continue
        rel_path = py_file.relative_to(root)
        try:
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
        except Exception:
            continue

        items = []
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                methods = [
                    f"{'async ' if isinstance(m, ast.AsyncFunctionDef) else ''}{m.name}()"
                    for m in node.body
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                ]
                items.append(f"  class {node.name}: {', '.join(methods)}")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
                items.append(f"  {prefix} {node.name}()")

        if items:
            symbols.append(f"📄 {rel_path}\n" + "\n".join(items))

    return symbols


def _build_dir_tree(root: Path) -> list[str]:
    """Построить дерево директорий проекта (без skip-папок и мусора)."""
    lines = []
    skip_dirs = {"__pycache__", ".venv", "venv", ".git", ".mypy_cache",
                 "models", "trees", "blobs", "logs", "handmade"}
    skip_extensions = {".wav", ".mp3", ".webp", ".png", ".jpg", ".jpeg",
                       ".bin", ".json", ".tag", ".lock"}

    def _walk(dir_path: Path, indent: int = 0):
        entries = sorted(dir_path.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        for entry in entries:
            if entry.name.startswith(".") and entry.name not in (".", ".."):
                continue
            prefix = "│   " * indent + "├── "
            if entry.is_dir():
                if entry.name in skip_dirs or any(
                    p in entry.name for p in SKIP_PARTS
                ):
                    continue
                lines.append(f"{prefix}{entry.name}/")
                _walk(entry, indent + 1)
            else:
                if entry.suffix.lower() in skip_extensions:
                    continue
                lines.append(f"{prefix}{entry.name}")

    _walk(root)
    return lines


def _build_module_section(filepath: Path, root: Path) -> str:
    """Генерирует markdown-секцию для одного файла."""
    rel_path = filepath.relative_to(root)
    try:
        tree = ast.parse(filepath.read_text(encoding="utf-8"))
    except Exception:
        return f"**{rel_path}** — (не удалось распарсить)\n"

    lines = [f"**{rel_path}**\n"]
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = []
            for m in node.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    prefix = "async " if isinstance(m, ast.AsyncFunctionDef) else ""
                    methods.append(f"`{prefix}{m.name}()`")
            if methods:
                lines.append(f"- `class {node.name}`: {', '.join(methods)}")
            else:
                lines.append(f"- `class {node.name}`")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
            lines.append(f"- `{prefix}{node.name}()`")

    return "\n".join(lines) + "\n"


def generate_architecture_md(root: Path, output_path: Optional[Path] = None) -> str:
    """
    Генерирует ARCHITECTURE.md из AST-анализа проекта.
    Возвращает содержимое файла.
    """
    if output_path is None:
        output_path = root / "ARCHITECTURE.md"

    # Дерево директорий
    dir_tree = _build_dir_tree(root)

    # Секции по файлам
    file_sections = []
    for py_file in sorted(root.rglob("*.py")):
        if any(p in py_file.parts for p in SKIP_PARTS):
            continue
        section = _build_module_section(py_file, root)
        if section:
            file_sections.append(section)

    content = f"""# ARCHITECTURE.md

> Сгенерировано автоматически через `arch_reviewer.py --generate-arch-doc`
> Дата генерации: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}

## Структура проекта

```
{chr(10).join(dir_tree)}
```

## Модули и API

"""
    content += "\n".join(file_sections)

    output_path.write_text(content, encoding="utf-8")
    return content


# ---------------------------------------------------------------------------
# Diff-анализ
# ---------------------------------------------------------------------------

def get_staged_diff() -> str:
    """Получить изменения, подготовленные к коммиту (git add)."""
    res = subprocess.run(
        ["git", "diff", "--cached", "--unified=5", "--no-color"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


def parse_diff_files(diff: str) -> list[tuple[str, str]]:
    """
    Парсит git diff, возвращает список (filepath, diff_hunk).
    Только добавленные/изменённые строки (префикс +).
    """
    files = []
    current_file = None
    current_hunk = []

    for line in diff.splitlines():
        if line.startswith("diff --git"):
            # Сохраняем предыдущий файл
            if current_file and current_hunk:
                files.append((current_file, "\n".join(current_hunk)))
            # Извлекаем путь: diff --git a/x.py b/x.py
            parts = line.split()
            if len(parts) >= 3:
                current_file = parts[2].lstrip("b/")
            current_hunk = []
        elif current_file:
            current_hunk.append(line)

    if current_file and current_hunk:
        files.append((current_file, "\n".join(current_hunk)))

    return files


def analyze_diff(diff: str) -> ReviewResult:
    """Анализирует staged diff по набору правил."""
    result = ReviewResult()
    diff_files = parse_diff_files(diff)

    if not diff_files:
        result.best_practices.append("В staged area нет изменений.")
        return result

    for filepath, hunk in diff_files:
        if not filepath.endswith(".py"):
            continue

        # Извлекаем только добавленные строки
        added_lines = [
            line.lstrip("+") for line in hunk.splitlines()
            if line.startswith("+") and not line.startswith("+++")
        ]
        added_text = "\n".join(added_lines)

        # Проверяем, есть ли тяжёлые паттерны в добавленном коде
        for pattern in HEAVY_SYNC_PATTERNS:
            if pattern in added_text:
                result.add(
                    "performance",
                    f"🔍 {filepath}: обнаружен потенциально тяжёлый паттерн '{pattern}' в добавленном коде. "
                    f"Проверь, не блокирует ли это event loop."
                )

        # Проверяем import тяжёлых модулей
        for line in added_lines:
            stripped = line.strip()
            if stripped.startswith("import ") or stripped.startswith("from "):
                for mod in HEAVY_MODULES:
                    if mod in stripped:
                        result.add(
                            "best_practices",
                            f"📦 {filepath}: импорт тяжёлого модуля '{mod}'. "
                            f"Рассмотри асинхронный аналог или отложенный импорт."
                        )

    return result


# ---------------------------------------------------------------------------
# Архитектурные проверки
# ---------------------------------------------------------------------------

def check_architecture_compliance(result: ReviewResult):
    """Проверяет соответствие ARCHITECTURE.md и структуре проекта."""
    arch_path = PROJECT_ROOT / "ARCHITECTURE.md"
    if arch_path.exists():
        result.best_practices.append(
            "✅ ARCHITECTURE.md найден — убедись, что изменения соответствуют документации."
        )
    else:
        result.best_practices.append(
            "⚠ ARCHITECTURE.md не найден — рекомендуется создать для фиксации архитектурных решений."
        )

    # Проверяем, что нет импортов из test/scripts в основной код
    diff = get_staged_diff()
    files = parse_diff_files(diff)
    for filepath, _ in files:
        if filepath.endswith(".py") and not any(
            p in filepath for p in ("tests/", "scripts/")
        ):
            # Проверяем на наличие импортов из тестов
            if "from tests" in diff and filepath in diff:
                result.add(
                    "architecture",
                    f"🏗 {filepath}: обнаружен импорт из tests/ в основной код."
                )


# ---------------------------------------------------------------------------
# Вывод
# ---------------------------------------------------------------------------

def print_result(result: ReviewResult, repo_map: Optional[list[str]] = None):
    """Выводит результат ревью в консоль."""
    print("\n" + "=" * 60)
    print("  АРХИТЕКТУРНОЕ РЕВЬЮ")
    print("=" * 60)

    status = "✅ ОДОБРЕНО" if result.approve else "❌ ТРЕБУЕТ ПРАВОК"
    print(f"\n  Статус: {status}")

    sections = [
        ("architecture_issues", "🏗 Архитектура"),
        ("performance_risks", "⚡ Производительность и Async"),
        ("best_practices", "🧹 Хорошие практики"),
    ]

    for key, title in sections:
        items = getattr(result, key)
        if items:
            print(f"\n{title}:")
            for item in items:
                print(f"  • {item}")

    if repo_map:
        print(f"\n{'─' * 60}")
        print("  КАРТА МОДУЛЕЙ ПРОЕКТА:")
        print("─" * 60)
        for line in repo_map:
            print(f"  {line}")

    print("\n" + "=" * 60)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def run_review(dry_run: bool = False) -> ReviewResult:
    """Запускает полный pipeline ревью."""
    diff = get_staged_diff()
    if not diff:
        print("Нет изменений в git stage (используйте git add).")
        result = ReviewResult()
        result.best_practices.append("Staged area пуста.")
        print_result(result)
        return result

    # 1. AST-анализ staged-файлов
    result = analyze_diff(diff)

    # 2. Архитектурные проверки
    check_architecture_compliance(result)

    # 3. Карта модулей
    repo_map = build_repo_map(PROJECT_ROOT)

    # 4. Вывод
    print_result(result, repo_map)

    if not result.approve and not dry_run:
        sys.exit(1)

    return result


if __name__ == "__main__":
    if "--generate-arch-doc" in sys.argv:
        print("Генерация ARCHITECTURE.md...")
        generate_architecture_md(PROJECT_ROOT)
        print(f"✅ ARCHITECTURE.md создан: {PROJECT_ROOT / 'ARCHITECTURE.md'}")
    else:
        dry_run = "--dry-run" in sys.argv
        run_review(dry_run=dry_run)
