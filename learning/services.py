import re
import sqlite3
import time
from decimal import Decimal

from django.conf import settings
from django.db import connections


class SQLExecutionError(Exception):
    """Безопасная ошибка выполнения пользовательского SQL."""


def normalize_value(value):
    """Приводит значения SQLite к стабильному виду для сравнения."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float, Decimal)):
        try:
            return Decimal(str(value)).normalize()
        except Exception:
            return str(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def normalize_rows(rows):
    return [tuple(normalize_value(value) for value in row) for row in rows]


def normalize_sql(sql):
    """Нормализация пробелов и завершающих ; для сравнения текста запросов."""
    sql = (sql or "").strip()
    sql = re.sub(r";+\s*$", "", sql)
    sql = re.sub(r"\s+", " ", sql)
    return sql.strip()


def _remove_leading_comments(sql):
    """Убирает комментарии в начале запроса, чтобы SELECT -- comment распознавался."""
    value = (sql or "").lstrip()
    while value:
        if value.startswith("--"):
            newline = value.find("\n")
            value = "" if newline == -1 else value[newline + 1:].lstrip()
        elif value.startswith("/*"):
            end = value.find("*/", 2)
            if end == -1:
                return value
            value = value[end + 2:].lstrip()
        else:
            break
    return value


def is_select_query(sql):
    """Разрешает только SELECT и WITH; окончательная защита — SQLite authorizer."""
    if not sql or len(sql) > 50000:
        return False
    query = _remove_leading_comments(sql)
    return bool(re.match(r"^(SELECT|WITH)\b", query, re.IGNORECASE))


def _json_value(value):
    """Преобразует значения SQLite в типы, которые можно сохранить в JSONField."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def serialize_result(rows, columns):
    """Формат результата эталонного SQL для хранения в Task.expected_result."""
    return {
        "columns": [str(column) for column in columns],
        "rows": [[_json_value(value) for value in row] for row in rows],
        "row_count": len(rows),
    }


def execute_readonly_query(sql):
    """
    Выполняет один читающий SELECT/CTE к учебной SQLite-БД.
    Запись, DDL, PRAGMA, ATTACH и несколько SQL-команд запрещены authorizer'ом.
    """
    if not is_select_query(sql):
        raise SQLExecutionError("Разрешены только SELECT-запросы и WITH (CTE).")

    connection = connections["trainer"]
    timeout_ms = int(getattr(settings, "SQL_TIMEOUT_MS", 3000))
    max_rows = int(getattr(settings, "SQL_MAX_ROWS", 200))
    started = time.monotonic()

    try:
        connection.ensure_connection()
        raw_connection = connection.connection
        if raw_connection is None:
            raise SQLExecutionError("Не удалось подключиться к учебной базе данных.")

        allowed_actions = {
            sqlite3.SQLITE_SELECT,
            sqlite3.SQLITE_READ,
            sqlite3.SQLITE_FUNCTION,
        }
        recursive_action = getattr(sqlite3, "SQLITE_RECURSIVE", None)
        if recursive_action is not None:
            allowed_actions.add(recursive_action)

        def authorizer(action, arg1, arg2, database, trigger):
            return (
                sqlite3.SQLITE_OK
                if action in allowed_actions
                else sqlite3.SQLITE_DENY
            )

        def progress_handler():
            return 1 if (time.monotonic() - started) * 1000 > timeout_ms else 0

        raw_connection.set_authorizer(authorizer)
        raw_connection.set_progress_handler(progress_handler, 1000)

        try:
            with connection.cursor() as cursor:
                cursor.execute(sql)
                if cursor.description is None:
                    raise SQLExecutionError("Запрос не вернул таблицу результатов.")

                columns = [description[0] for description in cursor.description]
                rows = cursor.fetchmany(max_rows + 1)

                if len(rows) > max_rows:
                    raise SQLExecutionError(
                        f"Слишком много строк в результате. Максимум: {max_rows}."
                    )
                return rows, columns

        except SQLExecutionError:
            raise
        except sqlite3.Error as error:
            message = str(error).split("\n")[0][:300]
            if "interrupted" in message.lower():
                raise SQLExecutionError(
                    "Превышено допустимое время выполнения запроса."
                ) from error
            raise SQLExecutionError(f"Ошибка SQL: {message}") from error
        finally:
            raw_connection.set_progress_handler(None, 0)
            raw_connection.set_authorizer(None)

    except SQLExecutionError:
        raise
    except Exception as error:
        raise SQLExecutionError(
            f"Не удалось выполнить запрос: {str(error).splitlines()[0][:250]}"
        ) from error


def compare_results(user_rows, user_cols, reference_rows, reference_cols, reference_sql):
    """Сравнивает имена столбцов и все строки результата, включая повторы и NULL."""
    normalized_user_cols = [str(column).strip().casefold() for column in user_cols]
    normalized_reference_cols = [
        str(column).strip().casefold() for column in reference_cols
    ]

    if normalized_user_cols != normalized_reference_cols:
        return False

    user_data = normalize_rows(user_rows)
    reference_data = normalize_rows(reference_rows)

    # При наличии ORDER BY в эталоне порядок строк считается частью ответа.
    ordered = bool(re.search(r"\bORDER\s+BY\b", reference_sql, re.IGNORECASE))
    if ordered:
        return user_data == reference_data

    # Сортировка сохраняет кратность строк: одинаковые строки нельзя потерять.
    return sorted(user_data, key=repr) == sorted(reference_data, key=repr)


def check_submission(sql, reference_sql):
    """
    Возвращает (верно, сообщение, строки, столбцы).
    Решение принимается, если запрос совпадает с эталоном ИЛИ совпадает его вывод.
    """
    sql = (sql or "").strip()
    reference_sql = (reference_sql or "").strip()

    if not sql:
        return False, "Введите SQL-запрос.", None, None

    if not is_select_query(sql):
        return (
            False,
            "Разрешены только SELECT-запросы и WITH (CTE).",
            None,
            None,
        )

    try:
        user_rows, user_cols = execute_readonly_query(sql)
    except SQLExecutionError as error:
        return False, str(error), None, None

    try:
        reference_rows, reference_cols = execute_readonly_query(reference_sql)
    except SQLExecutionError as error:
        return (
            False,
            f"Ошибка эталонного решения. Сообщите преподавателю: {error}",
            user_rows,
            user_cols,
        )

    same_sql = normalize_sql(sql) == normalize_sql(reference_sql)
    same_output = compare_results(
        user_rows,
        user_cols,
        reference_rows,
        reference_cols,
        reference_sql,
    )

    if same_sql or same_output:
        return True, "Верно! Результат совпадает с эталоном.", user_rows, user_cols

    return (
        False,
        "Запрос выполнен, но его вывод отличается от ожидаемого.",
        user_rows,
        user_cols,
    )
