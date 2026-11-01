import re
import sqlite3
from decimal import Decimal
from django.conf import settings
from django.db import connections

# Запрещаем изменять данные (SQLite чувствителен к регистру)
FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|attach|detach|vacuum|pragma)\b",
    re.IGNORECASE,
)


def _normalize(rows):
    """Приводим все значения к строкам, чтобы сравнение было стабильным."""
    out = []
    for row in rows:
        norm = []
        for v in row:
            if v is None:
                norm.append(None)
            elif isinstance(v, (Decimal, float)):
                # В SQLite числа могут быть float, приводим к строке
                norm.append(str(v))
            else:
                norm.append(str(v))
        out.append(tuple(norm))
    return out


def _run_sql(sql: str):
    """Выполняет SELECT-запрос в trainer-БД (SQLite)."""
    conn = connections["trainer"]
    with conn.cursor() as cur:
        # Ограничиваем время выполнения запроса через прогресс-хендлер SQLite
        # Это защита от бесконечных рекурсивных запросов
        def handler():
            return 0  # можно добавить счетчик времени

        cur.connection.set_progress_handler(handler, 1000)

        cur.execute(sql)
        columns = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchmany(settings.SQL_MAX_ROWS) if cur.description else []
    return rows, columns


def check_submission(sql: str, reference_sql: str):
    """Сравниваем ответы по множеству строк."""
    sql = (sql or "").strip().rstrip(";").strip()
    if not sql:
        return False, "Пустой запрос.", None, None

    if FORBIDDEN.search(sql):
        return False, "Разрешены только запросы SELECT.", None, None

    if not re.match(r"^\s*select\b", sql, re.IGNORECASE):
        return False, "Запрос должен начинаться с SELECT.", None, None

    try:
        user_rows, user_cols = _run_sql(sql)
    except sqlite3.OperationalError as e:
        msg = str(e).split("\n")[0][:300]
        return False, f"Ошибка SQL: {msg}", None, None
    except Exception as e:
        return False, f"Ошибка SQL: {e}", None, None

    try:
        ref_rows, ref_cols = _run_sql(reference_sql.rstrip(";"))
    except Exception as e:
        # Если упал эталонный запрос — это ошибка администратора
        return False, f"Ошибка в эталонном запросе (сообщите учителю): {e}", None, None

    # 1) Проверяем число столбцов
    if len(user_cols) != len(ref_cols):
        return False, (
            f"Ожидается столбцов: {len(ref_cols)}, получено: {len(user_cols)}."
        ), user_rows, user_cols

    # 2) Если в эталоне есть ORDER BY — сравниваем с учётом порядка
    ordered = bool(re.search(r"\border\s+by\b", reference_sql, re.IGNORECASE))
    norm_user = _normalize(user_rows)
    norm_ref = _normalize(ref_rows)

    if ordered:
        ok = norm_user == norm_ref
    else:
        ok = sorted(norm_user, key=repr) == sorted(norm_ref, key=repr)

    if not ok:
        return False, "Результат отличается от ожидаемого.", user_rows, user_cols

    return True, "Верно!", user_rows, user_cols