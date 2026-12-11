-- =====================================================================
-- SchoolMeteo: расширение базы school_weather (MySQL 8.0)
-- Запускать в phpMyAdmin: выбрать базу school_weather -> вкладка SQL -> вставить -> Вперёд.
-- Скрипт добавляет то, чего не хватало по ТЗ и SRS: учётные записи и роли, журнал аудита,
-- кеш внешнего API, связь «задание - погодное состояние», мягкое удаление измерений.
-- Именование по стандарту: snake_case, единственное число, uniq_/idx_/fk_/chk_, COMMENT на всём.
-- =====================================================================
SET NAMES utf8mb4;

-- 1. Мягкое удаление и защита от дубликатов измерений (ТЗ: пара station_id + measured_at уникальна)
ALTER TABLE `measurement`
  ADD COLUMN `is_deleted` TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'Мягкое удаление: 0 - запись активна, 1 - в корзине',
  ADD UNIQUE INDEX `uniq_measurement_station_id_measured_at` (`station_id`, `measured_at`),
  ADD INDEX `idx_measurement_is_deleted` (`is_deleted`);

-- 2. Недостающие погодные состояния из ТЗ (WIND, NDEF)
INSERT IGNORE INTO `weather` (`code`, `name`, `description`) VALUES
('wind', 'Сильный ветер', 'Скорость ветра не менее 15 м/с'),
('ndef', 'Не определено', 'Ни одно правило определения состояния не сработало');

-- 3. Учётные записи пользователей (роли: admin, teacher, student)
CREATE TABLE `user_account` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT 'Идентификатор учётной записи',
  `login` VARCHAR(50) NOT NULL COMMENT 'Уникальный логин',
  `password_hash` VARCHAR(200) NOT NULL COMMENT 'Хэш пароля PBKDF2-SHA256 в формате pbkdf2$соль$хэш',
  `role` VARCHAR(20) NOT NULL COMMENT 'Роль: admin - администратор, teacher - учитель, student - ученик',
  `school_id` BIGINT NULL COMMENT 'Школа пользователя; NULL у администратора сети',
  `student_id` BIGINT NULL COMMENT 'Связанная карточка ученика (только для роли student)',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1 COMMENT 'Признак активности: 0 - учётная запись заблокирована',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Дата создания записи',
  `updated_at` TIMESTAMP NULL ON UPDATE CURRENT_TIMESTAMP COMMENT 'Дата последнего изменения',
  PRIMARY KEY (`id`),
  UNIQUE INDEX `uniq_user_account_login` (`login`),
  INDEX `idx_user_account_school_id` (`school_id`),
  INDEX `idx_user_account_student_id` (`student_id`),
  CONSTRAINT `fk_user_account_school` FOREIGN KEY (`school_id`) REFERENCES `school` (`id`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_user_account_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`id`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `chk_user_account_role` CHECK (`role` IN ('admin', 'teacher', 'student'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Учётные записи пользователей приложения';

INSERT INTO `user_account` (`login`, `password_hash`, `role`, `school_id`, `student_id`, `is_active`, `created_at`) VALUES
('admin', 'pbkdf2$a1b2c3d4e5f60718293a4b5c6d7e8f90$87bc2a891e42774531a50ad74e2e37eff3288d2e31f637d1b4291d0bf79795b8', 'admin', NULL, NULL, 1, '2026-10-16 19:40:00'),
('teacher1', 'pbkdf2$0f1e2d3c4b5a69788796a5b4c3d2e1f0$cd2b6e738c0821768f970e6d9fd169003502280164f0538aa85f7dcb4187dbb8', 'teacher', 1, NULL, 1, '2026-10-16 19:40:00'),
('teacher2', 'pbkdf2$1122334455667788990011aabbccddee$58640f7ccb301d7f04b20e277d07416d40e4b9086dce946646ab7475bfb82c20', 'teacher', 2, NULL, 1, '2026-10-16 19:40:00'),
('student1', 'pbkdf2$ffeeddccbbaa99887766554433221100$f39e31d1d4e2b6a6d800814110c29205f5896d51f5220313ec4d14b70dee97d0', 'student', 1, 1, 1, '2026-10-16 19:40:00'),
('student2', 'pbkdf2$abcdefabcdefabcdefabcdefabcdefab$037627457c9af0cd1ef5cdaacae5e69479610055dd087b27ac998444915311d0', 'student', 1, 2, 1, '2026-10-16 19:40:00');

-- 4. Журнал аудита (кто, что, когда, с какого IP)
CREATE TABLE `audit_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT 'Идентификатор записи журнала',
  `user_account_id` BIGINT NULL COMMENT 'Пользователь, выполнивший действие; NULL при неудачном входе',
  `action` VARCHAR(40) NOT NULL COMMENT 'Код действия: login, login_failed, create, update, delete, import, sync и др.',
  `entity` VARCHAR(40) NULL COMMENT 'Имя таблицы, к которой относится действие',
  `entity_id` BIGINT NULL COMMENT 'Идентификатор изменённой записи',
  `details` VARCHAR(255) NULL COMMENT 'Описание действия (без паролей и ключей)',
  `ip_address` VARCHAR(45) NOT NULL COMMENT 'IP-адрес клиента (IPv4 или IPv6)',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Дата и время события',
  PRIMARY KEY (`id`),
  INDEX `idx_audit_log_user_account_id` (`user_account_id`),
  INDEX `idx_audit_log_action` (`action`),
  INDEX `idx_audit_log_created_at` (`created_at`),
  CONSTRAINT `fk_audit_log_user_account` FOREIGN KEY (`user_account_id`) REFERENCES `user_account` (`id`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Журнал аудита действий пользователей';

INSERT INTO `audit_log` (`user_account_id`, `action`, `entity`, `entity_id`, `details`, `ip_address`, `created_at`) VALUES
(1, 'login', 'user_account', 1, 'Успешный вход', '127.0.0.1', '2026-10-16 19:45:00'),
(2, 'create', 'measurement', 5, 'Ручной ввод измерения', '192.168.1.15', '2026-10-16 19:50:00'),
(NULL, 'login_failed', 'user_account', NULL, 'Неверный пароль для login=teacher1', '192.168.1.20', '2026-10-17 08:05:00'),
(3, 'login', 'user_account', 3, 'Успешный вход', '10.0.0.7', '2026-10-17 09:10:00'),
(4, 'update', 'task_submission', 4, 'Ученик сохранил ответ', '192.168.1.31', '2026-10-17 09:30:00');

-- 5. Кеш ответов внешнего API (OpenWeather / WeatherAPI)
CREATE TABLE `api_cache` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT 'Идентификатор записи кеша',
  `data_source_id` BIGINT NOT NULL COMMENT 'Источник данных (data_source)',
  `station_id` BIGINT NULL COMMENT 'Станция, для которой выполнялся запрос',
  `request_key` VARCHAR(190) NOT NULL COMMENT 'Ключ запроса, например openweather:KZN-001',
  `response_json` JSON NOT NULL COMMENT 'Тело ответа API в формате JSON',
  `status` VARCHAR(20) NOT NULL DEFAULT 'ok' COMMENT 'Статус записи: ok или error',
  `fetched_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Дата и время получения ответа',
  `expires_at` DATETIME NOT NULL COMMENT 'Срок жизни кеша (TTL); после него запись считается устаревшей',
  PRIMARY KEY (`id`),
  INDEX `idx_api_cache_request_key` (`request_key`),
  INDEX `idx_api_cache_expires_at` (`expires_at`),
  INDEX `idx_api_cache_data_source_id` (`data_source_id`),
  INDEX `idx_api_cache_station_id` (`station_id`),
  CONSTRAINT `fk_api_cache_data_source` FOREIGN KEY (`data_source_id`) REFERENCES `data_source` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_api_cache_station` FOREIGN KEY (`station_id`) REFERENCES `station` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_api_cache_status` CHECK (`status` IN ('ok', 'error'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Кеш ответов внешних погодных API';

INSERT INTO `api_cache` (`data_source_id`, `station_id`, `request_key`, `response_json`, `status`, `fetched_at`, `expires_at`) VALUES
(2, 1, 'openweather:KZN-001', '{"coord": {"lat": 55.7962, "lon": 49.1088}, "weather": [{"id": 600, "main": "Snow", "description": "небольшой снег"}], "main": {"temp": -3.2, "pressure": 1014, "humidity": 86}, "wind": {"speed": 4.1}, "snow": {"1h": 0.3}, "dt": 1795770000, "name": "Kazan"}', 'ok', '2026-11-27 09:00:05', '2026-11-27 09:10:05');

-- 6. Связь M:N «учебное задание - погодное состояние» (имя: сущности по алфавиту)
CREATE TABLE `school_task_weather` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT 'Идентификатор связи',
  `school_task_id` BIGINT NOT NULL COMMENT 'Учебное задание',
  `weather_id` BIGINT NOT NULL COMMENT 'Погодное состояние, с которым связано задание',
  PRIMARY KEY (`id`),
  UNIQUE INDEX `uniq_school_task_weather_school_task_id_weather_id` (`school_task_id`, `weather_id`),
  INDEX `idx_school_task_weather_weather_id` (`weather_id`),
  CONSTRAINT `fk_school_task_weather_school_task` FOREIGN KEY (`school_task_id`) REFERENCES `school_task` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_school_task_weather_weather` FOREIGN KEY (`weather_id`) REFERENCES `weather` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Связь M:N: учебные задания и погодные состояния';

INSERT INTO `school_task_weather` (`school_task_id`, `weather_id`) VALUES
(1, 1), (1, 2), (2, 3), (2, 4), (3, 3), (4, 5);
