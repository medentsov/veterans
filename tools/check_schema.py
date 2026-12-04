#!/usr/bin/env python3
"""Проверка схемы и сида БД без Qt.

Создаёт базу в памяти, применяет все миграции из resources/db по порядку
и проверяет ограничения и идемпотентность сида.

Запуск: python3 tools/check_schema.py

Повторяет логику Migrations.cpp: вырезание комментариев `--` и разбиение по `;`.
"""

import re
import sqlite3
import sys
from pathlib import Path

DB_DIR = Path(__file__).resolve().parent.parent / "resources" / "db"
MIGRATIONS = sorted(DB_DIR.glob("*.sql"))

checks = 0
failures = []


def check(name, fn):
    global checks
    checks += 1
    try:
        fn()
        print(f"  ok   {name}")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"{name}: {exc}")
        print(f"  FAIL {name}: {exc}")


def statements_of(path):
    sql = path.read_text(encoding="utf-8")
    sql = re.sub(r"--.*", "", sql)
    return [s.strip() for s in sql.split(";") if s.strip()]


def apply(con, path):
    for statement in statements_of(path):
        con.execute(statement)


def build():
    con = sqlite3.connect(":memory:")
    con.execute("PRAGMA foreign_keys = ON")
    for version, path in enumerate(MIGRATIONS, start=1):
        apply(con, path)
        con.execute(f"PRAGMA user_version = {version}")
    return con


def expect_error(con, sql, params=()):
    try:
        con.execute(sql, params)
    except sqlite3.IntegrityError:
        con.rollback()
        return
    raise AssertionError("ограничение не сработало")


def count(con, table):
    return con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def main():
    if not MIGRATIONS:
        print(f"нет миграций в {DB_DIR}")
        return 1

    con = build()

    check("все таблицы созданы", lambda: (
        con.execute("SELECT count(*) FROM sqlite_master "
                    "WHERE type='table' AND name IN "
                    "('category','subscription','person')").fetchone()[0] == 3
        or (_ for _ in ()).throw(AssertionError("не все таблицы"))))

    check("индексы созданы (6)", lambda: (
        con.execute("SELECT count(*) FROM sqlite_master WHERE type='index' "
                    "AND name LIKE 'idx_person_%'").fetchone()[0] == 6
        or (_ for _ in ()).throw(AssertionError("индексов не 6"))))

    check("резерв корзины: поле deleted_at", lambda: (
        any(row[1] == "deleted_at"
            for row in con.execute("PRAGMA table_info(person)"))
        or (_ for _ in ()).throw(AssertionError("нет поля deleted_at"))))

    check(f"версия схемы = {len(MIGRATIONS)}", lambda: (
        con.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)
        or (_ for _ in ()).throw(AssertionError("неверная user_version"))))

    check("категорий 9", lambda: count(con, "category") == 9
          or (_ for _ in ()).throw(AssertionError(f"категорий {count(con, 'category')}")))
    check("подписок 2", lambda: count(con, "subscription") == 2
          or (_ for _ in ()).throw(AssertionError(f"подписок {count(con, 'subscription')}")))

    check("названия категорий из ТЗ", lambda: (
        [row[0] for row in con.execute(
            "SELECT name FROM category ORDER BY sort_order")] == [
            "Ветеран труда", "Инвалид", "Участник боевых действий",
            "Участник СВО", "Член семьи СВО", "Ликвидатор ЧАЭС",
            "Несовершеннолетний узник", "Дети войны", "Без льгот"]
        or (_ for _ in ()).throw(AssertionError("названия не совпадают"))))

    def seed_twice():
        seed = next(p for p in MIGRATIONS if p.name == "002_seed.sql")
        apply(con, seed)
        apply(con, seed)
        if count(con, "category") != 9 or count(con, "subscription") != 2:
            raise AssertionError("сид создал дубликаты")

    check("сид идемпотентен (повторный запуск)", seed_twice)

    person_sql = """
        INSERT INTO person (last_name, first_name, middle_name, birth_date,
                            microdistrict, street, house, building, apartment,
                            category_id, visit_date, uik,
                            subscription_id, subscription_year,
                            created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    person_order = (
        "last_name", "first_name", "middle_name", "birth_date",
        "microdistrict", "street", "house", "building", "apartment",
        "category_id", "visit_date", "uik",
        "subscription_id", "subscription_year",
        "created_at", "updated_at",
    )

    def person_values(**overrides):
        values = {
            "last_name": "Иванов", "first_name": "Иван",
            "middle_name": "Иванович", "birth_date": "1948-03-12",
            "microdistrict": 7, "street": "ул. Ленина", "house": "15",
            "building": "2", "apartment": "41", "category_id": 1,
            "visit_date": "2026-03-17", "uik": 289,
            "subscription_id": 1, "subscription_year": 2026,
            "created_at": "2026-11-19 12:00:00",
            "updated_at": "2026-11-19 12:00:00",
        }
        values.update(overrides)
        return tuple(values[name] for name in person_order)

    def insert_valid():
        con.execute(person_sql, person_values())
        con.commit()

    check("корректная запись вставляется", insert_valid)

    check("микрорайон 0 отклоняется",
          lambda: expect_error(con, person_sql, person_values(microdistrict="0")))
    check("микрорайон 1000 отклоняется",
          lambda: expect_error(con, person_sql, person_values(microdistrict="1000")))
    check("составной микрорайон принимается",
          lambda: (con.execute(person_sql,
                               person_values(microdistrict="Северный"))
                   or con.commit() or True))
    check("микрорайон из 20 символов принимается",
          lambda: (con.execute(person_sql, person_values(
                       microdistrict="Северо-Западный 1234"))
                   or con.commit() or True))
    check("микрорайон из 21 символа отклоняется",
          lambda: expect_error(con, person_sql,
                               person_values(microdistrict="Северо-Западный 12345")))
    check("пустой микрорайон отклоняется",
          lambda: expect_error(con, person_sql, person_values(microdistrict="")))
    check("дата рождения не в ISO отклоняется",
          lambda: expect_error(con, person_sql,
                               person_values(birth_date="12.03.1948")))
    check("дата посещения с днём принимается (31-е число)",
          lambda: (con.execute(person_sql,
                               person_values(visit_date="2026-01-31"))
                   or con.commit() or True))
    check("дата посещения не в ISO отклоняется",
          lambda: expect_error(con, person_sql,
                               person_values(visit_date="17.03.2026")))
    check("несуществующая дата посещения отклоняется",
          lambda: expect_error(con, person_sql,
                               person_values(visit_date="2026-02-30")))
    check("дата посещения до 1990 отклоняется",
          lambda: expect_error(con, person_sql,
                               person_values(visit_date="1989-12-31")))
    check("УИК 99 отклоняется",
          lambda: expect_error(con, person_sql, person_values(uik=99)))
    check("УИК 1000 отклоняется",
          lambda: expect_error(con, person_sql, person_values(uik=1000)))
    check("УИК 100–999 принимается",
          lambda: (con.execute(person_sql, person_values(uik=333))
                   or con.commit() or True))
    check("подписка без года отклоняется",
          lambda: expect_error(con, person_sql,
                               person_values(subscription_year=None)))
    check("год подписки без газеты отклоняется",
          lambda: expect_error(con, person_sql,
                               person_values(subscription_id=None)))
    check("несуществующая категория отклоняется",
          lambda: expect_error(con, person_sql, person_values(category_id=99)))
    check("удаление используемой категории отклоняется",
          lambda: expect_error(con, "DELETE FROM category WHERE id = 1"))

    con.execute("UPDATE person SET phone = '12345', phone_type = 0")
    con.commit()

    check("домашний телефон 5 цифр принимается",
          lambda: (con.execute("UPDATE person SET phone = '12345', phone_type = 0")
                   or con.commit() or True))

    check("домашний телефон из 6 цифр отклоняется",
          lambda: expect_error(con, "UPDATE person SET phone = '123456' WHERE id = 1"))

    check("мобильный телефон принимается",
          lambda: (con.execute("UPDATE person SET phone = '70000000000', phone_type = 1")
                   or con.commit() or True))

    check("мобильный с 5 цифрами отклоняется",
          lambda: expect_error(con, "UPDATE person SET phone = '12345', phone_type = 1"))

    check("пустой телефон допускается",
          lambda: (con.execute("UPDATE person SET phone = '' WHERE id = 1")
                   or con.commit() or True))

    con.close()

    print(f"\nМиграций: {len(MIGRATIONS)}, проверок: {checks}, "
          f"провалов: {len(failures)}")
    if failures:
        print("Провалы:")
        for item in failures:
            print(" -", item)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
