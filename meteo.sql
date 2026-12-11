-- Предметная область: «Школьная метеосеть»
-- Целевая СУБД: MySQL 8.0.16+ (CHECK constraints enforced), InnoDB, utf8mb4.
-- Перед запуском можно создать отдельную БД: CREATE DATABASE school_meteonet CHARACTER SET utf8mb4;
-- Внешние погодные API не вызываются этим скриптом; data_source хранит сведения об источниках.

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS task_submission;
DROP TABLE IF EXISTS school_task;
DROP TABLE IF EXISTS measurement;
DROP TABLE IF EXISTS student;
DROP TABLE IF EXISTS station;
DROP TABLE IF EXISTS weather;
DROP TABLE IF EXISTS data_source;
DROP TABLE IF EXISTS school;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE school (
    id BIGINT NOT NULL AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL,
    city VARCHAR(100) NOT NULL,
    address VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    CONSTRAINT uniq_school_name_city UNIQUE (name, city)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Школы-участники школьной метеосети';

CREATE TABLE data_source (
    id BIGINT NOT NULL AUTO_INCREMENT,
    name VARCHAR(80) NOT NULL,
    source_type VARCHAR(30) NOT NULL,
    base_url VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    CONSTRAINT uniq_data_source_name UNIQUE (name),
    CONSTRAINT chk_data_source_type CHECK (source_type IN ('sensor', 'api', 'manual'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Источники метеоданных';

CREATE TABLE weather (
    id BIGINT NOT NULL AUTO_INCREMENT,
    code VARCHAR(40) NOT NULL,
    name VARCHAR(80) NOT NULL,
    description VARCHAR(255) NULL,
    PRIMARY KEY (id),
    CONSTRAINT uniq_weather_code UNIQUE (code),
    CONSTRAINT uniq_weather_name UNIQUE (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Справочник погодных состояний';

CREATE TABLE station (
    id BIGINT NOT NULL AUTO_INCREMENT,
    school_id BIGINT NOT NULL,
    station_code VARCHAR(40) NOT NULL,
    name VARCHAR(120) NOT NULL,
    latitude DECIMAL(9,6) NOT NULL,
    longitude DECIMAL(9,6) NOT NULL,
    installed_at DATE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id),
    CONSTRAINT uniq_station_code UNIQUE (station_code),
    CONSTRAINT chk_station_latitude CHECK (latitude BETWEEN -90 AND 90),
    CONSTRAINT chk_station_longitude CHECK (longitude BETWEEN -180 AND 180),
    CONSTRAINT fk_station_school FOREIGN KEY (school_id) REFERENCES school(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_station_school (school_id),
    INDEX idx_station_active (is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Метеостанции и их географическое положение';

CREATE TABLE student (
    id BIGINT NOT NULL AUTO_INCREMENT,
    school_id BIGINT NOT NULL,
    student_code VARCHAR(40) NOT NULL,
    first_name VARCHAR(80) NOT NULL,
    last_name VARCHAR(80) NOT NULL,
    grade_level TINYINT NOT NULL,
    enrolled_at DATE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    CONSTRAINT uniq_student_code UNIQUE (student_code),
    CONSTRAINT chk_student_grade CHECK (grade_level BETWEEN 1 AND 11),
    CONSTRAINT fk_student_school FOREIGN KEY (school_id) REFERENCES school(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_student_school (school_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Ученики, участвующие в учебных заданиях';

CREATE TABLE measurement (
    id BIGINT NOT NULL AUTO_INCREMENT,
    station_id BIGINT NOT NULL,
    weather_id BIGINT NOT NULL,
    data_source_id BIGINT NOT NULL,
    measured_at DATETIME NOT NULL,
    temperature_c DECIMAL(5,2) NOT NULL,
    humidity_pct DECIMAL(5,2) NULL,
    pressure_hpa DECIMAL(7,2) NULL,
    wind_speed_ms DECIMAL(6,2) NULL,
    precipitation_mm DECIMAL(7,2) NULL,
    validation_status VARCHAR(20) NOT NULL DEFAULT 'pending',
    received_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    CONSTRAINT chk_measurement_temperature CHECK (temperature_c BETWEEN -60 AND 60),
    CONSTRAINT chk_measurement_humidity CHECK (humidity_pct IS NULL OR humidity_pct BETWEEN 0 AND 100),
    CONSTRAINT chk_measurement_pressure CHECK (pressure_hpa IS NULL OR pressure_hpa BETWEEN 870 AND 1085),
    CONSTRAINT chk_measurement_wind CHECK (wind_speed_ms IS NULL OR wind_speed_ms BETWEEN 0 AND 60),
    CONSTRAINT chk_measurement_precipitation CHECK (precipitation_mm IS NULL OR precipitation_mm >= 0),
    CONSTRAINT chk_measurement_validation CHECK (validation_status IN ('pending', 'valid', 'rejected')),
    CONSTRAINT fk_measurement_station FOREIGN KEY (station_id) REFERENCES station(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_measurement_weather FOREIGN KEY (weather_id) REFERENCES weather(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_measurement_data_source FOREIGN KEY (data_source_id) REFERENCES data_source(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_measurement_station_time (station_id, measured_at),
    INDEX idx_measurement_weather (weather_id),
    INDEX idx_measurement_source (data_source_id),
    INDEX idx_measurement_status (validation_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Погодные измерения, включая статус проверки';

CREATE TABLE school_task (
    id BIGINT NOT NULL AUTO_INCREMENT,
    school_id BIGINT NOT NULL,
    title VARCHAR(160) NOT NULL,
    instructions TEXT NOT NULL,
    assigned_at DATE NOT NULL,
    due_at DATE NULL,
    PRIMARY KEY (id),
    CONSTRAINT chk_school_task_dates CHECK (due_at IS NULL OR due_at >= assigned_at),
    CONSTRAINT fk_school_task_school FOREIGN KEY (school_id) REFERENCES school(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_school_task_school (school_id),
    INDEX idx_school_task_due_at (due_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Учебные задания на основе метеоданных';

CREATE TABLE task_submission (
    id BIGINT NOT NULL AUTO_INCREMENT,
    school_task_id BIGINT NOT NULL,
    student_id BIGINT NOT NULL,
    submitted_at DATETIME NULL,
    answer_text TEXT NULL,
    score TINYINT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'assigned',
    PRIMARY KEY (id),
    CONSTRAINT uniq_task_submission_student UNIQUE (school_task_id, student_id),
    CONSTRAINT chk_task_submission_score CHECK (score IS NULL OR score BETWEEN 1 AND 5),
    CONSTRAINT chk_task_submission_status CHECK (status IN ('assigned', 'submitted', 'checked', 'late')),
    CONSTRAINT fk_task_submission_task FOREIGN KEY (school_task_id) REFERENCES school_task(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_task_submission_student FOREIGN KEY (student_id) REFERENCES student(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_task_submission_student (student_id),
    INDEX idx_task_submission_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Связь учеников и заданий с результатом выполнения';

-- Справочники и организации: 4–5 записей на таблицу.
INSERT INTO school (id, name, city, address) VALUES
(1, 'Школа № 12', 'Казань', 'ул. Лесная, 8'),
(2, 'Лицей № 3', 'Самара', 'пр. Науки, 15'),
(3, 'Гимназия № 7', 'Пермь', 'ул. Садовая, 21'),
(4, 'Школа № 41', 'Томск', 'ул. Метеорологическая, 4');

INSERT INTO data_source (id, name, source_type, base_url) VALUES
(1, 'Локальный датчик', 'sensor', NULL),
(2, 'OpenWeather', 'api', 'https://api.openweathermap.org'),
(3, 'WeatherAPI', 'api', 'https://www.weatherapi.com'),
(4, 'Ручной ввод учителем', 'manual', NULL);

INSERT INTO weather (id, code, name, description) VALUES
(1, 'clear', 'Ясно', 'Преимущественно ясное небо'),
(2, 'cloudy', 'Облачно', 'Облачность без значительных осадков'),
(3, 'rain', 'Дождь', 'Жидкие атмосферные осадки'),
(4, 'snow', 'Снег', 'Твёрдые атмосферные осадки'),
(5, 'fog', 'Туман', 'Ухудшение видимости из-за взвешенных капель');

INSERT INTO station (id, school_id, station_code, name, latitude, longitude, installed_at, is_active) VALUES
(1, 1, 'KZN-001', 'Школьный двор — север', 55.796200, 49.108800, '1978-05-12', TRUE),
(2, 2, 'SAM-001', 'Крыша лабораторного корпуса', 53.195900, 50.100200, '2016-09-01', TRUE),
(3, 3, 'PER-001', 'Метеоплощадка гимназии', 58.010500, 56.250200, '2021-04-15', TRUE),
(4, 4, 'TOM-001', 'Спортивная площадка', 56.497700, 84.974400, '2012-10-20', FALSE);

INSERT INTO student (id, school_id, student_code, first_name, last_name, grade_level, enrolled_at) VALUES
(1, 1, 'KZN-7A-001', 'Алина', 'Иванова', 7, '2023-09-01'),
(2, 1, 'KZN-8B-002', 'Дамир', 'Сафин', 8, '2022-09-01'),
(3, 2, 'SAM-9A-003', 'Мария', 'Петрова', 9, '2021-09-01'),
(4, 3, 'PER-6B-004', 'Илья', 'Соколов', 6, '2024-09-02'),
(5, 4, 'TOM-10A-005', 'Ева', 'Кузнецова', 10, '2020-09-01');

INSERT INTO measurement
(id, station_id, weather_id, data_source_id, measured_at, temperature_c, humidity_pct, pressure_hpa, wind_speed_ms, precipitation_mm, validation_status)
VALUES
(1, 1, 1, 1, '1979-01-15 09:00:00', -12.50, 72.00, 1018.20, 2.10, 0.00, 'valid'),
(2, 2, 2, 2, '2017-10-04 12:30:00', 11.80, 65.00, 1009.40, 3.50, 0.00, 'valid'),
(3, 3, 3, 3, '2024-05-18 14:00:00', 16.20, 88.00, 1002.10, 4.20, 6.50, 'pending'),
(4, 4, 4, 1, '2025-12-02 08:15:00', -5.70, 91.00, 1005.00, 1.80, 2.30, 'rejected'),
(5, 1, 5, 4, '2026-10-10 07:45:00', 4.30, 98.00, 1011.70, 0.40, 0.00, 'valid');

INSERT INTO school_task (id, school_id, title, instructions, assigned_at, due_at) VALUES
(1, 1, 'Сравнение температуры', 'Сравните температуру утром и днём по архиву станции.', '2024-09-10', '2024-09-20'),
(2, 2, 'Карта осадков', 'Отметьте на карте станции с зарегистрированными осадками.', '2025-02-03', '2025-02-17'),
(3, 3, 'Проверка измерений', 'Найдите измерения со статусом pending и предложите проверку.', '2025-04-01', '2025-04-15'),
(4, 4, 'Историческая погода', 'Сравните историческую запись с современными наблюдениями.', '2026-10-01', '2026-10-30');

INSERT INTO task_submission (id, school_task_id, student_id, submitted_at, answer_text, score, status) VALUES
(1, 1, 1, '2024-09-18 15:20:00', 'Днём температура выше, чем утром.', 5, 'checked'),
(2, 1, 2, '2024-09-20 10:00:00', 'Температура повысилась на 4 градуса.', 4, 'checked'),
(3, 2, 3, '2025-02-16 12:00:00', 'Наибольшие осадки отмечены у станции PER-001.', 3, 'checked'),
(4, 3, 4, NULL, NULL, NULL, 'assigned'),
(5, 4, 5, '2026-10-12 09:15:00', 'Историческая запись показывает отрицательную температуру.', 5, 'submitted');
