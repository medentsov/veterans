-- Версия 4: микрорайон может быть числовым или составным.
--
-- «Цифры» — целое 1..999 (как раньше).
-- «Составной» — произвольный текст до 20 символов: «Северный», «12-й», «мкр. 5А».
-- Значение хранится как TEXT: числовые записи остаются строками «7», «12» и
-- читаются/сортируются как числа, если состоят только из цифр.
--
-- SQLite не умеет менять тип существующей колонки, поэтому таблица
-- пересобирается: новая таблица → перенос данных → замена → индексы.

CREATE TABLE person_new (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    last_name         TEXT    NOT NULL,
    first_name        TEXT    NOT NULL,
    middle_name       TEXT    NOT NULL DEFAULT '',
    birth_date        TEXT    NOT NULL
                      CHECK (birth_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    microdistrict     TEXT    NOT NULL
                      CHECK (length(microdistrict) BETWEEN 1 AND 20)
                      CHECK (microdistrict = trim(microdistrict))
                      CHECK (microdistrict GLOB '*[^0-9]*'
                             OR (CAST(microdistrict AS INTEGER) BETWEEN 1 AND 999)),
    street            TEXT    NOT NULL DEFAULT '',
    house             TEXT    NOT NULL DEFAULT '',
    building          TEXT    NOT NULL DEFAULT '',
    apartment         TEXT    NOT NULL DEFAULT '',
    category_id       INTEGER REFERENCES category(id),
    visit_month       INTEGER CHECK (visit_month IS NULL OR visit_month BETWEEN 1 AND 12),
    visit_year        INTEGER CHECK (visit_year IS NULL OR visit_year BETWEEN 1990 AND 2100),
    subscription_id   INTEGER REFERENCES subscription(id),
    subscription_year INTEGER CHECK (subscription_year IS NULL OR subscription_year BETWEEN 2000 AND 2100),
    phone_type        INTEGER NOT NULL DEFAULT 0
                      CHECK (phone_type IN (0, 1)),
    phone             TEXT    NOT NULL DEFAULT ''
                      CHECK (phone = ''
                             OR (phone_type = 0
                                 AND phone GLOB '[0-9][0-9][0-9][0-9][0-9]')
                             OR (phone_type = 1
                                 AND phone GLOB '7[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]')),
    created_at        TEXT    NOT NULL,
    updated_at        TEXT    NOT NULL,
    deleted_at        TEXT,

    CHECK ((visit_month IS NULL AND visit_year IS NULL)
           OR (visit_month IS NOT NULL AND visit_year IS NOT NULL)),
    CHECK ((subscription_id IS NULL AND subscription_year IS NULL)
           OR (subscription_id IS NOT NULL AND subscription_year IS NOT NULL))
);

INSERT INTO person_new (
    id, last_name, first_name, middle_name, birth_date, microdistrict,
    street, house, building, apartment, category_id, visit_month, visit_year,
    subscription_id, subscription_year, phone_type, phone,
    created_at, updated_at, deleted_at)
SELECT
    id, last_name, first_name, middle_name, birth_date, microdistrict,
    street, house, building, apartment, category_id, visit_month, visit_year,
    subscription_id, subscription_year, phone_type, phone,
    created_at, updated_at, deleted_at
FROM person;

DROP TABLE person;
ALTER TABLE person_new RENAME TO person;

CREATE INDEX idx_person_name     ON person(last_name, first_name);
CREATE INDEX idx_person_birth    ON person(birth_date);
CREATE INDEX idx_person_micro    ON person(microdistrict);
CREATE INDEX idx_person_visit    ON person(visit_year);
CREATE INDEX idx_person_category ON person(category_id);
CREATE INDEX idx_person_sub      ON person(subscription_id);
