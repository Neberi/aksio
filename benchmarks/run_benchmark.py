"""Воспроизводимый сравнительный микробенчмарк поиска для практической работы 7.

Для каждой пары «реализация — корпус — запрос»: 5 прогревов и 30 замеров.
Порядок A/B чередуется по парным наблюдениям. Результат независимо проверяется
эталонной реализацией токенизации на основе категорий Unicode.
"""
from __future__ import annotations

import csv
import json
import math
import platform
import statistics
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.search import search as search_in_memory          # noqa: E402
from app.search_sql import SqlSearchIndex                   # noqa: E402

BENCH = ROOT / "benchmarks"
RESULTS = BENCH / "results"
QUERIES = ["история", "елка", "ценности образования", ""]
PRIMARY_QUERY = "история"
WARMUP = 5
OBSERVATIONS = 30
COUNTS = (100, 1000, 10000)


def p95_nearest_rank(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def generate(count: int) -> Path:
    out = BENCH / f"benchmark_{count}.json"
    if not out.exists():
        subprocess.run(
            [sys.executable, str(BENCH / "generate_benchmark.py"),
             "--count", str(count), "--output", str(out),
             "--source", str(ROOT / "data" / "content_seed.json")],
            check=True,
        )
    return out


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def reference_tokens(text: str) -> list[str]:
    """Независимая эталонная токенизация по Unicode-категориям L* и Nd."""
    normalized = (text or "").lower().replace("ё", "е")
    tokens: list[str] = []
    current: list[str] = []
    for char in normalized:
        category = unicodedata.category(char)
        if category.startswith("L") or category == "Nd":
            current.append(char)
        elif current:
            tokens.append("".join(current))
            current = []
    if current:
        tokens.append("".join(current))
    return list(dict.fromkeys(tokens))


def reference_search(items: list[dict], query: str) -> list[dict]:
    query_tokens = reference_tokens(query)
    if not query_tokens:
        return list(items)
    found = []
    for item in items:
        text = " ".join(str(item.get(key, "")) for key in ("title", "summary", "body"))
        item_tokens = set(reference_tokens(text))
        if all(token in item_tokens for token in query_tokens):
            found.append(item)
    return found


def measure_pair(memory_fn, sql_fn, items: list[dict], query: str) -> tuple[list[float], list[float], list[list[str]]]:
    for _ in range(WARMUP):
        memory_fn(items, query)
    for _ in range(WARMUP):
        sql_fn(items, query)

    memory_times: list[float] = []
    sql_times: list[float] = []
    order: list[list[str]] = []
    for observation in range(OBSERVATIONS):
        sequence = [("memory", memory_fn), ("sql", sql_fn)]
        if observation % 2:
            sequence.reverse()
        order.append([name for name, _ in sequence])
        for name, fn in sequence:
            started = time.perf_counter_ns()
            fn(items, query)
            elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
            (memory_times if name == "memory" else sql_times).append(elapsed_ms)
    return memory_times, sql_times, order


def write_outputs(all_results: dict) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "benchmark_results.json").write_text(
        json.dumps(all_results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    environment = {
        "python": sys.version,
        "platform": platform.platform(),
        "processor": platform.processor() or "not reported",
        "primary_query": PRIMARY_QUERY,
        "warmups_per_implementation_series": WARMUP,
        "observations_per_implementation_series": OBSERVATIONS,
        "p95_method": "nearest-rank; for n=30, sorted position 29 (1-based)",
        "pair_order_rule": "even observation: memory then sql; odd observation: sql then memory",
    }
    (RESULTS / "benchmark_environment.json").write_text(
        json.dumps(environment, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    with (RESULTS / "benchmark_measurements.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["count", "query", "implementation", "observation", "elapsed_ms"])
        for count, queries in all_results["corpora"].items():
            for query, metrics in queries.items():
                for implementation in ("memory", "sql"):
                    for number, elapsed in enumerate(metrics[implementation]["raw_ms"], 1):
                        writer.writerow([count, query, implementation, number, f"{elapsed:.9f}"])

    with (RESULTS / "benchmark_summary.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["count", "query", "implementation", "median_ms", "p95_ms", "total", "independent_match"])
        for count, queries in all_results["corpora"].items():
            for query, metrics in queries.items():
                for implementation in ("memory", "sql"):
                    item = metrics[implementation]
                    writer.writerow([count, query, implementation, f"{item['median_ms']:.6f}",
                                     f"{item['p95_ms']:.6f}", metrics["total"], item["independent_match"]])

    lines = [
        "# Отчёт о микробенчмарке поиска Aksio", "",
        "Сравниваются последовательный поиск в памяти Python и поиск через SQLite FTS5. Для каждого корпуса и запроса результат обеих реализаций сравнивается с независимым эталоном токенизации по категориям Unicode L* и Nd. Индекс SQLite строится до измерения.", "",
        f"Основной запрос: `{PRIMARY_QUERY}`. Дополнительные запросы: `елка`, `ценности образования`, пустой запрос. Для каждой пары «объём — запрос — реализация» выполнено {WARMUP} прогревов и {OBSERVATIONS} замеров. Порядок измерений чередуется: чётная пара A/B, нечётная B/A. Единица времени — миллисекунды.", "",
        "p95 вычислен методом nearest-rank: для 30 отсортированных наблюдений берётся 29-е значение. Для основного запроса выполнено 180 измерений (3 объёма × 2 реализации × 30 наблюдений). Дополнительные запросы расширяют эксперимент.", "",
        "| Записей | Реализация | Медиана, мс | p95, мс | Результатов |", "|---:|---|---:|---:|---:|"
    ]
    for count, queries in all_results["corpora"].items():
        metrics = queries[PRIMARY_QUERY]
        for implementation, label in (("memory", "Python в памяти"), ("sql", "SQLite FTS5")):
            item = metrics[implementation]
            lines.append(f"| {count} | {label} | {item['median_ms']:.3f} | {item['p95_ms']:.3f} | {metrics['total']} |")
    lines += ["", "## Дополнительные запросы", "", "| Записей | Запрос | Python: медиана / p95 | SQLite: медиана / p95 | Эталон совпал |", "|---:|---|---:|---:|---|"]
    for count, queries in all_results["corpora"].items():
        for query, metrics in queries.items():
            label = query or "(пустой)"
            lines.append(f"| {count} | `{label}` | {metrics['memory']['median_ms']:.3f} / {metrics['memory']['p95_ms']:.3f} | {metrics['sql']['median_ms']:.3f} / {metrics['sql']['p95_ms']:.3f} | {metrics['memory']['independent_match'] and metrics['sql']['independent_match']} |")
    lines += ["", "## Ограничения", "", "- Это локальный микробенчмарк синтетических корпусов, а не нагрузочное испытание развёрнутого веб-сервера.", "- Время построения FTS5-индекса не включено в измерение запроса; оно выполняется до таймера.", "- Результаты зависят от оборудования, версий Python/SQLite и фоновой нагрузки.", "- Сырые наблюдения сохранены в `benchmark_measurements.csv`; агрегаты — в `benchmark_summary.csv`; полный результат и порядок измерений — в `benchmark_results.json`.", "- Повторный запуск `python benchmarks/run_benchmark.py` пересоздаёт результаты измерений.", ""]
    (RESULTS / "benchmark_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    all_results = {
        "primary_query": PRIMARY_QUERY,
        "warmups": WARMUP,
        "observations": OBSERVATIONS,
        "pair_order_rule": "even: memory then sql; odd: sql then memory",
        "corpora": {},
    }
    for count in COUNTS:
        path = generate(count)
        items = load(path)
        print(f"\n=== {count} записей ===")
        sql_index = SqlSearchIndex()
        sql_index.rebuild(items)
        per_query = {}

        for query in QUERIES:
            expected = [item["id"] for item in reference_search(items, query)]
            memory_result = [item["id"] for item in search_in_memory(items, query)]
            sql_result = [item["id"] for item in sql_index.search(items, query)]
            memory_ok = memory_result == expected
            sql_ok = sql_result == expected
            if not (memory_ok and sql_ok):
                raise AssertionError(f"Результаты не совпали с независимым эталоном: count={count}, q={query!r}")

            memory_times, sql_times, order = measure_pair(search_in_memory, sql_index.search, items, query)
            per_query[query] = {
                "memory": {"median_ms": statistics.median(memory_times), "p95_ms": p95_nearest_rank(memory_times), "raw_ms": memory_times, "independent_match": memory_ok},
                "sql": {"median_ms": statistics.median(sql_times), "p95_ms": p95_nearest_rank(sql_times), "raw_ms": sql_times, "independent_match": sql_ok},
                "total": len(expected),
                "pair_order": order,
            }
            print(f"  q={query!r}: total={len(expected)} "
                  f"Python median={per_query[query]['memory']['median_ms']:.3f} ms "
                  f"p95={per_query[query]['memory']['p95_ms']:.3f} ms | "
                  f"SQLite median={per_query[query]['sql']['median_ms']:.3f} ms "
                  f"p95={per_query[query]['sql']['p95_ms']:.3f} ms")
        sql_index.close()
        all_results["corpora"][count] = per_query

    write_outputs(all_results)
    print(f"\nРезультаты и CSV сохранены в: {RESULTS}")


if __name__ == "__main__":
    main()
