-- phpMyAdmin SQL Dump
-- version 5.2.0
-- https://www.phpmyadmin.net/
--
-- Хост: 127.0.0.1:3306
-- Время создания: Дек 11 2026 г., 09:15
-- Версия сервера: 8.0.30
-- Версия PHP: 7.4.30

SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
START TRANSACTION;
SET time_zone = "+00:00";


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;

--
-- База данных: `school_weather`
--

-- --------------------------------------------------------

--
-- Структура таблицы `api_cache`
--

CREATE TABLE `api_cache` (
  `id` bigint NOT NULL COMMENT 'Идентификатор записи кеша',
  `data_source_id` bigint NOT NULL COMMENT 'Источник данных (data_source)',
  `station_id` bigint DEFAULT NULL COMMENT 'Станция, для которой выполнялся запрос',
  `request_key` varchar(190) NOT NULL COMMENT 'Ключ запроса, например openweather:KZN-001',
  `response_json` json NOT NULL COMMENT 'Тело ответа API в формате JSON',
  `status` varchar(20) NOT NULL DEFAULT 'ok' COMMENT 'Статус записи: ok или error',
  `fetched_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Дата и время получения ответа',
  `expires_at` datetime NOT NULL COMMENT 'Срок жизни кеша (TTL); после него запись считается устаревшей'
) ;

--
-- Дамп данных таблицы `api_cache`
--

INSERT INTO `api_cache` (`id`, `data_source_id`, `station_id`, `request_key`, `response_json`, `status`, `fetched_at`, `expires_at`) VALUES
(1, 2, 1, 'openweather:KZN-001', '{\"dt\": 1795770000, \"main\": {\"temp\": -3.2, \"humidity\": 86, \"pressure\": 1014}, \"name\": \"Kazan\", \"snow\": {\"1h\": 0.3}, \"wind\": {\"speed\": 4.1}, \"coord\": {\"lat\": 55.7962, \"lon\": 49.1088}, \"weather\": [{\"id\": 600, \"main\": \"Snow\", \"description\": \"небольшой снег\"}]}', 'ok', '2026-11-27 06:00:05', '2026-11-27 09:10:05');

-- --------------------------------------------------------

--
-- Структура таблицы `audit_log`
--

CREATE TABLE `audit_log` (
  `id` bigint NOT NULL COMMENT 'Идентификатор записи журнала',
  `user_account_id` bigint DEFAULT NULL COMMENT 'Пользователь, выполнивший действие; NULL при неудачном входе',
  `action` varchar(40) NOT NULL COMMENT 'Код действия: login, login_failed, create, update, delete, import, sync и др.',
  `entity` varchar(40) DEFAULT NULL COMMENT 'Имя таблицы, к которой относится действие',
  `entity_id` bigint DEFAULT NULL COMMENT 'Идентификатор изменённой записи',
  `details` varchar(255) DEFAULT NULL COMMENT 'Описание действия (без паролей и ключей)',
  `ip_address` varchar(45) NOT NULL COMMENT 'IP-адрес клиента (IPv4 или IPv6)',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Дата и время события'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Журнал аудита действий пользователей';

--
-- Дамп данных таблицы `audit_log`
--

INSERT INTO `audit_log` (`id`, `user_account_id`, `action`, `entity`, `entity_id`, `details`, `ip_address`, `created_at`) VALUES
(1, 1, 'login', 'user_account', 1, 'Успешный вход', '127.0.0.1', '2026-10-16 16:45:00'),
(2, 2, 'create', 'measurement', 5, 'Ручной ввод измерения', '192.168.1.15', '2026-10-16 16:50:00'),
(3, NULL, 'login_failed', 'user_account', NULL, 'Неверный пароль для login=teacher1', '192.168.1.20', '2026-10-17 05:05:00'),
(4, 3, 'login', 'user_account', 3, 'Успешный вход', '10.0.0.7', '2026-10-17 06:10:00'),
(5, 4, 'update', 'task_submission', 4, 'Ученик сохранил ответ', '192.168.1.31', '2026-10-17 06:30:00'),
(6, 1, 'login', 'user_account', 1, 'Успешный вход', '192.168.0.131', '2026-11-28 02:03:05'),
(7, 1, 'create', 'measurement', 6, '27.11.2026 12:00, t=-3.2', '192.168.0.131', '2026-11-28 02:03:19'),
(8, 1, 'sync', 'measurement', 6, 'KZN-001: Кеш от 27.11.2026 09:00 (API недоступен: API-ключ не задан в config.ini)', '192.168.0.131', '2026-11-28 02:03:19'),
(9, 1, 'logout', 'user_account', 1, 'Выход из системы', '192.168.0.131', '2026-11-28 02:03:25'),
(10, 2, 'login', 'user_account', 2, 'Успешный вход', '192.168.0.131', '2026-11-28 02:03:48'),
(11, 2, 'logout', 'user_account', 2, 'Выход из системы', '192.168.0.131', '2026-11-28 02:03:54'),
(12, 4, 'login', 'user_account', 4, 'Успешный вход', '192.168.0.131', '2026-11-28 02:04:11'),
(13, 1, 'login', 'user_account', 1, 'Успешный вход', '198.18.0.1', '2026-12-09 23:26:37'),
(14, 1, 'export', 'measurement', NULL, ',t.xlsx: 6 строк (XLSX)', '198.18.0.1', '2026-12-09 23:26:53'),
(15, 1, 'create', 'measurement', 7, '10.12.2026 02:27, t=-25.0', '198.18.0.1', '2026-12-09 23:27:31'),
(16, 1, 'logout', 'user_account', 1, 'Выход из системы', '198.18.0.1', '2026-12-09 23:28:49'),
(17, 1, 'login', 'user_account', 1, 'Успешный вход', '198.18.0.1', '2026-12-10 00:29:34'),
(18, 1, 'logout', 'user_account', 1, 'Выход из системы', '198.18.0.1', '2026-12-10 00:29:59'),
(19, 1, 'login', 'user_account', 1, 'Успешный вход', '192.168.0.131', '2026-12-11 00:37:58'),
(20, 1, 'login', 'user_account', 1, 'Успешный вход', '198.18.0.1', '2026-12-11 02:32:42'),
(21, 1, 'export', 'measurement', NULL, 'test.xlsx: 7 строк (XLSX)', '198.18.0.1', '2026-12-11 02:34:33'),
(22, 1, 'login', 'user_account', 1, 'Успешный вход', '198.18.0.1', '2026-12-11 02:52:18');

-- --------------------------------------------------------

--
-- Структура таблицы `data_source`
--

CREATE TABLE `data_source` (
  `id` bigint NOT NULL,
  `name` varchar(80) NOT NULL,
  `source_type` varchar(30) NOT NULL,
  `base_url` varchar(255) DEFAULT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP
) ;

--
-- Дамп данных таблицы `data_source`
--

INSERT INTO `data_source` (`id`, `name`, `source_type`, `base_url`, `created_at`) VALUES
(1, 'Локальный датчик', 'sensor', NULL, '2026-10-16 19:31:34'),
(2, 'OpenWeather', 'api', 'https://api.openweathermap.org', '2026-10-16 19:31:34'),
(3, 'WeatherAPI', 'api', 'https://www.weatherapi.com', '2026-10-16 19:31:34'),
(4, 'Ручной ввод учителем', 'manual', NULL, '2026-10-16 19:31:34');

-- --------------------------------------------------------

--
-- Структура таблицы `measurement`
--

CREATE TABLE `measurement` (
  `id` bigint NOT NULL,
  `station_id` bigint NOT NULL,
  `weather_id` bigint NOT NULL,
  `data_source_id` bigint NOT NULL,
  `measured_at` datetime NOT NULL,
  `temperature_c` decimal(5,2) NOT NULL,
  `humidity_pct` decimal(5,2) DEFAULT NULL,
  `pressure_hpa` decimal(7,2) DEFAULT NULL,
  `wind_speed_ms` decimal(6,2) DEFAULT NULL,
  `precipitation_mm` decimal(7,2) DEFAULT NULL,
  `validation_status` varchar(20) NOT NULL DEFAULT 'pending',
  `received_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `is_deleted` tinyint(1) NOT NULL DEFAULT '0' COMMENT 'Мягкое удаление: 0 - запись активна, 1 - в корзине'
) ;

--
-- Дамп данных таблицы `measurement`
--

INSERT INTO `measurement` (`id`, `station_id`, `weather_id`, `data_source_id`, `measured_at`, `temperature_c`, `humidity_pct`, `pressure_hpa`, `wind_speed_ms`, `precipitation_mm`, `validation_status`, `received_at`, `is_deleted`) VALUES
(1, 1, 1, 1, '1979-01-15 09:00:00', '-12.50', '72.00', '1018.20', '2.10', '0.00', 'valid', '2026-10-16 19:31:34', 0),
(2, 2, 2, 2, '2017-10-04 12:30:00', '11.80', '65.00', '1009.40', '3.50', '0.00', 'valid', '2026-10-16 19:31:34', 0),
(3, 3, 3, 3, '2024-05-18 14:00:00', '16.20', '88.00', '1002.10', '4.20', '6.50', 'pending', '2026-10-16 19:31:34', 0),
(4, 4, 4, 1, '2025-12-02 08:15:00', '-5.70', '91.00', '1005.00', '1.80', '2.30', 'rejected', '2026-10-16 19:31:34', 0),
(5, 1, 5, 4, '2026-10-10 07:45:00', '4.30', '98.00', '1011.70', '0.40', '0.00', 'valid', '2026-10-16 19:31:34', 0);

-- --------------------------------------------------------

--
-- Структура таблицы `school`
--

CREATE TABLE `school` (
  `id` bigint NOT NULL,
  `name` varchar(150) NOT NULL,
  `city` varchar(100) NOT NULL,
  `address` varchar(255) NOT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Школы-участники школьной метеосети';

--
-- Дамп данных таблицы `school`
--

INSERT INTO `school` (`id`, `name`, `city`, `address`, `created_at`) VALUES
(1, 'Школа № 12', 'Казань', 'ул. Лесная, 8', '2026-10-16 19:31:34'),
(2, 'Лицей № 3', 'Самара', 'пр. Науки, 15', '2026-10-16 19:31:34'),
(3, 'Гимназия № 7', 'Пермь', 'ул. Садовая, 21', '2026-10-16 19:31:34'),
(4, 'Школа № 41', 'Томск', 'ул. Метеорологическая, 4', '2026-10-16 19:31:34');

-- --------------------------------------------------------

--
-- Структура таблицы `school_task`
--

CREATE TABLE `school_task` (
  `id` bigint NOT NULL,
  `school_id` bigint NOT NULL,
  `title` varchar(160) NOT NULL,
  `instructions` text NOT NULL,
  `assigned_at` date NOT NULL,
  `due_at` date DEFAULT NULL
) ;

--
-- Дамп данных таблицы `school_task`
--

INSERT INTO `school_task` (`id`, `school_id`, `title`, `instructions`, `assigned_at`, `due_at`) VALUES
(1, 1, 'Сравнение температуры', 'Сравните температуру утром и днём по архиву станции.', '2024-09-10', '2024-09-20'),
(2, 2, 'Карта осадков', 'Отметьте на карте станции с зарегистрированными осадками.', '2025-02-03', '2025-02-17'),
(3, 3, 'Проверка измерений', 'Найдите измерения со статусом pending и предложите проверку.', '2025-04-01', '2025-04-15'),
(4, 4, 'Историческая погода', 'Сравните историческую запись с современными наблюдениями.', '2026-10-01', '2026-10-30');

-- --------------------------------------------------------

--
-- Структура таблицы `school_task_weather`
--

CREATE TABLE `school_task_weather` (
  `id` bigint NOT NULL COMMENT 'Идентификатор связи',
  `school_task_id` bigint NOT NULL COMMENT 'Учебное задание',
  `weather_id` bigint NOT NULL COMMENT 'Погодное состояние, с которым связано задание'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Связь M:N: учебные задания и погодные состояния';

--
-- Дамп данных таблицы `school_task_weather`
--

INSERT INTO `school_task_weather` (`id`, `school_task_id`, `weather_id`) VALUES
(1, 1, 1),
(2, 1, 2),
(3, 2, 3),
(4, 2, 4),
(5, 3, 3),
(6, 4, 5);

-- --------------------------------------------------------

--
-- Структура таблицы `station`
--

CREATE TABLE `station` (
  `id` bigint NOT NULL,
  `school_id` bigint NOT NULL,
  `station_code` varchar(40) NOT NULL,
  `name` varchar(120) NOT NULL,
  `latitude` decimal(9,6) NOT NULL,
  `longitude` decimal(9,6) NOT NULL,
  `installed_at` date NOT NULL,
  `is_active` tinyint(1) NOT NULL DEFAULT '1'
) ;

--
-- Дамп данных таблицы `station`
--

INSERT INTO `station` (`id`, `school_id`, `station_code`, `name`, `latitude`, `longitude`, `installed_at`, `is_active`) VALUES
(1, 1, 'KZN-001', 'Школьный двор — север', '55.796200', '49.108800', '1978-05-12', 1),
(2, 2, 'SAM-001', 'Крыша лабораторного корпуса', '53.195900', '50.100200', '2016-09-01', 1),
(3, 3, 'PER-001', 'Метеоплощадка гимназии', '58.010500', '56.250200', '2021-04-15', 1),
(4, 4, 'TOM-001', 'Спортивная площадка', '56.497700', '84.974400', '2012-10-20', 0);

-- --------------------------------------------------------

--
-- Структура таблицы `student`
--

CREATE TABLE `student` (
  `id` bigint NOT NULL,
  `school_id` bigint NOT NULL,
  `student_code` varchar(40) NOT NULL,
  `first_name` varchar(80) NOT NULL,
  `last_name` varchar(80) NOT NULL,
  `grade_level` tinyint NOT NULL,
  `enrolled_at` date NOT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP
) ;

--
-- Дамп данных таблицы `student`
--

INSERT INTO `student` (`id`, `school_id`, `student_code`, `first_name`, `last_name`, `grade_level`, `enrolled_at`, `created_at`) VALUES
(1, 1, 'KZN-7A-001', 'Алина', 'Иванова', 7, '2023-09-01', '2026-10-16 19:31:34'),
(2, 1, 'KZN-8B-002', 'Дамир', 'Сафин', 8, '2022-09-01', '2026-10-16 19:31:34'),
(3, 2, 'SAM-9A-003', 'Мария', 'Петрова', 9, '2021-09-01', '2026-10-16 19:31:34'),
(4, 3, 'PER-6B-004', 'Илья', 'Соколов', 6, '2024-09-02', '2026-10-16 19:31:34'),
(5, 4, 'TOM-10A-005', 'Ева', 'Кузнецова', 10, '2020-09-01', '2026-10-16 19:31:34');

-- --------------------------------------------------------

--
-- Структура таблицы `task_submission`
--

CREATE TABLE `task_submission` (
  `id` bigint NOT NULL,
  `school_task_id` bigint NOT NULL,
  `student_id` bigint NOT NULL,
  `submitted_at` datetime DEFAULT NULL,
  `answer_text` text,
  `score` tinyint DEFAULT NULL,
  `status` varchar(20) NOT NULL DEFAULT 'assigned'
) ;

--
-- Дамп данных таблицы `task_submission`
--

INSERT INTO `task_submission` (`id`, `school_task_id`, `student_id`, `submitted_at`, `answer_text`, `score`, `status`) VALUES
(1, 1, 1, '2024-09-18 15:20:00', 'Днём температура выше, чем утром.', 5, 'checked'),
(2, 1, 2, '2024-09-20 10:00:00', 'Температура повысилась на 4 градуса.', 4, 'checked'),
(3, 2, 3, '2025-02-16 12:00:00', 'Наибольшие осадки отмечены у станции PER-001.', 3, 'checked'),
(4, 3, 4, NULL, NULL, NULL, 'assigned'),
(5, 4, 5, '2026-10-12 09:15:00', 'Историческая запись показывает отрицательную температуру.', 5, 'submitted');

-- --------------------------------------------------------

--
-- Структура таблицы `user_account`
--

CREATE TABLE `user_account` (
  `id` bigint NOT NULL COMMENT 'Идентификатор учётной записи',
  `login` varchar(50) NOT NULL COMMENT 'Уникальный логин',
  `password_hash` varchar(200) NOT NULL COMMENT 'Хэш пароля PBKDF2-SHA256 в формате pbkdf2$соль$хэш',
  `role` varchar(20) NOT NULL COMMENT 'Роль: admin - администратор, teacher - учитель, student - ученик',
  `school_id` bigint DEFAULT NULL COMMENT 'Школа пользователя; NULL у администратора сети',
  `student_id` bigint DEFAULT NULL COMMENT 'Связанная карточка ученика (только для роли student)',
  `is_active` tinyint(1) NOT NULL DEFAULT '1' COMMENT 'Признак активности: 0 - учётная запись заблокирована',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Дата создания записи',
  `updated_at` timestamp NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP COMMENT 'Дата последнего изменения'
) ;

--
-- Дамп данных таблицы `user_account`
--

INSERT INTO `user_account` (`id`, `login`, `password_hash`, `role`, `school_id`, `student_id`, `is_active`, `created_at`, `updated_at`) VALUES
(1, 'admin', 'pbkdf2$a1b2c3d4e5f60718293a4b5c6d7e8f90$87bc2a891e42774531a50ad74e2e37eff3288d2e31f637d1b4291d0bf79795b8', 'admin', NULL, NULL, 1, '2026-10-16 16:40:00', NULL),
(2, 'teacher1', 'pbkdf2$0f1e2d3c4b5a69788796a5b4c3d2e1f0$cd2b6e738c0821768f970e6d9fd169003502280164f0538aa85f7dcb4187dbb8', 'teacher', 1, NULL, 1, '2026-10-16 16:40:00', NULL),
(3, 'teacher2', 'pbkdf2$1122334455667788990011aabbccddee$58640f7ccb301d7f04b20e277d07416d40e4b9086dce946646ab7475bfb82c20', 'teacher', 2, NULL, 1, '2026-10-16 16:40:00', NULL),
(4, 'student1', 'pbkdf2$ffeeddccbbaa99887766554433221100$f39e31d1d4e2b6a6d800814110c29205f5896d51f5220313ec4d14b70dee97d0', 'student', 1, 1, 1, '2026-10-16 16:40:00', NULL),
(5, 'student2', 'pbkdf2$abcdefabcdefabcdefabcdefabcdefab$037627457c9af0cd1ef5cdaacae5e69479610055dd087b27ac998444915311d0', 'student', 1, 2, 1, '2026-10-16 16:40:00', NULL);

-- --------------------------------------------------------

--
-- Структура таблицы `weather`
--

CREATE TABLE `weather` (
  `id` bigint NOT NULL,
  `code` varchar(40) NOT NULL,
  `name` varchar(80) NOT NULL,
  `description` varchar(255) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Справочник погодных состояний';

--
-- Дамп данных таблицы `weather`
--

INSERT INTO `weather` (`id`, `code`, `name`, `description`) VALUES
(1, 'clear', 'Ясно', 'Преимущественно ясное небо'),
(2, 'cloudy', 'Облачно', 'Облачность без значительных осадков'),
(3, 'rain', 'Дождь', 'Жидкие атмосферные осадки'),
(4, 'snow', 'Снег', 'Твёрдые атмосферные осадки'),
(5, 'fog', 'Туман', 'Ухудшение видимости из-за взвешенных капель'),
(6, 'wind', 'Сильный ветер', 'Скорость ветра не менее 15 м/с'),
(7, 'ndef', 'Не определено', 'Ни одно правило определения состояния не сработало');

--
-- Индексы сохранённых таблиц
--

--
-- Индексы таблицы `api_cache`
--
ALTER TABLE `api_cache`
  ADD PRIMARY KEY (`id`),
  ADD KEY `idx_api_cache_request_key` (`request_key`),
  ADD KEY `idx_api_cache_expires_at` (`expires_at`),
  ADD KEY `idx_api_cache_data_source_id` (`data_source_id`),
  ADD KEY `idx_api_cache_station_id` (`station_id`);

--
-- Индексы таблицы `audit_log`
--
ALTER TABLE `audit_log`
  ADD PRIMARY KEY (`id`),
  ADD KEY `idx_audit_log_user_account_id` (`user_account_id`),
  ADD KEY `idx_audit_log_action` (`action`),
  ADD KEY `idx_audit_log_created_at` (`created_at`);

--
-- Индексы таблицы `data_source`
--
ALTER TABLE `data_source`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uniq_data_source_name` (`name`);

--
-- Индексы таблицы `measurement`
--
ALTER TABLE `measurement`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uniq_measurement_station_id_measured_at` (`station_id`,`measured_at`),
  ADD KEY `idx_measurement_station_time` (`station_id`,`measured_at`),
  ADD KEY `idx_measurement_weather` (`weather_id`),
  ADD KEY `idx_measurement_source` (`data_source_id`),
  ADD KEY `idx_measurement_status` (`validation_status`),
  ADD KEY `idx_measurement_is_deleted` (`is_deleted`);

--
-- Индексы таблицы `school`
--
ALTER TABLE `school`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uniq_school_name_city` (`name`,`city`);

--
-- Индексы таблицы `school_task`
--
ALTER TABLE `school_task`
  ADD PRIMARY KEY (`id`),
  ADD KEY `idx_school_task_school` (`school_id`),
  ADD KEY `idx_school_task_due_at` (`due_at`);

--
-- Индексы таблицы `school_task_weather`
--
ALTER TABLE `school_task_weather`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uniq_school_task_weather_school_task_id_weather_id` (`school_task_id`,`weather_id`),
  ADD KEY `idx_school_task_weather_weather_id` (`weather_id`);

--
-- Индексы таблицы `station`
--
ALTER TABLE `station`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uniq_station_code` (`station_code`),
  ADD KEY `idx_station_school` (`school_id`),
  ADD KEY `idx_station_active` (`is_active`);

--
-- Индексы таблицы `student`
--
ALTER TABLE `student`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uniq_student_code` (`student_code`),
  ADD KEY `idx_student_school` (`school_id`);

--
-- Индексы таблицы `task_submission`
--
ALTER TABLE `task_submission`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uniq_task_submission_student` (`school_task_id`,`student_id`),
  ADD KEY `idx_task_submission_student` (`student_id`),
  ADD KEY `idx_task_submission_status` (`status`);

--
-- Индексы таблицы `user_account`
--
ALTER TABLE `user_account`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uniq_user_account_login` (`login`),
  ADD KEY `idx_user_account_school_id` (`school_id`),
  ADD KEY `idx_user_account_student_id` (`student_id`);

--
-- Индексы таблицы `weather`
--
ALTER TABLE `weather`
  ADD PRIMARY KEY (`id`),
  ADD UNIQUE KEY `uniq_weather_code` (`code`),
  ADD UNIQUE KEY `uniq_weather_name` (`name`);

--
-- AUTO_INCREMENT для сохранённых таблиц
--

--
-- AUTO_INCREMENT для таблицы `api_cache`
--
ALTER TABLE `api_cache`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT COMMENT 'Идентификатор записи кеша';

--
-- AUTO_INCREMENT для таблицы `audit_log`
--
ALTER TABLE `audit_log`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT COMMENT 'Идентификатор записи журнала', AUTO_INCREMENT=23;

--
-- AUTO_INCREMENT для таблицы `data_source`
--
ALTER TABLE `data_source`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT для таблицы `measurement`
--
ALTER TABLE `measurement`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT для таблицы `school`
--
ALTER TABLE `school`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=5;

--
-- AUTO_INCREMENT для таблицы `school_task`
--
ALTER TABLE `school_task`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT для таблицы `school_task_weather`
--
ALTER TABLE `school_task_weather`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT COMMENT 'Идентификатор связи', AUTO_INCREMENT=7;

--
-- AUTO_INCREMENT для таблицы `station`
--
ALTER TABLE `station`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT для таблицы `student`
--
ALTER TABLE `student`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT для таблицы `task_submission`
--
ALTER TABLE `task_submission`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT;

--
-- AUTO_INCREMENT для таблицы `user_account`
--
ALTER TABLE `user_account`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT COMMENT 'Идентификатор учётной записи';

--
-- AUTO_INCREMENT для таблицы `weather`
--
ALTER TABLE `weather`
  MODIFY `id` bigint NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=8;

--
-- Ограничения внешнего ключа сохраненных таблиц
--

--
-- Ограничения внешнего ключа таблицы `api_cache`
--
ALTER TABLE `api_cache`
  ADD CONSTRAINT `fk_api_cache_data_source` FOREIGN KEY (`data_source_id`) REFERENCES `data_source` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  ADD CONSTRAINT `fk_api_cache_station` FOREIGN KEY (`station_id`) REFERENCES `station` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;

--
-- Ограничения внешнего ключа таблицы `audit_log`
--
ALTER TABLE `audit_log`
  ADD CONSTRAINT `fk_audit_log_user_account` FOREIGN KEY (`user_account_id`) REFERENCES `user_account` (`id`) ON DELETE SET NULL ON UPDATE CASCADE;

--
-- Ограничения внешнего ключа таблицы `measurement`
--
ALTER TABLE `measurement`
  ADD CONSTRAINT `fk_measurement_data_source` FOREIGN KEY (`data_source_id`) REFERENCES `data_source` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  ADD CONSTRAINT `fk_measurement_station` FOREIGN KEY (`station_id`) REFERENCES `station` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  ADD CONSTRAINT `fk_measurement_weather` FOREIGN KEY (`weather_id`) REFERENCES `weather` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;

--
-- Ограничения внешнего ключа таблицы `school_task`
--
ALTER TABLE `school_task`
  ADD CONSTRAINT `fk_school_task_school` FOREIGN KEY (`school_id`) REFERENCES `school` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;

--
-- Ограничения внешнего ключа таблицы `school_task_weather`
--
ALTER TABLE `school_task_weather`
  ADD CONSTRAINT `fk_school_task_weather_school_task` FOREIGN KEY (`school_task_id`) REFERENCES `school_task` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
  ADD CONSTRAINT `fk_school_task_weather_weather` FOREIGN KEY (`weather_id`) REFERENCES `weather` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;

--
-- Ограничения внешнего ключа таблицы `station`
--
ALTER TABLE `station`
  ADD CONSTRAINT `fk_station_school` FOREIGN KEY (`school_id`) REFERENCES `school` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;

--
-- Ограничения внешнего ключа таблицы `student`
--
ALTER TABLE `student`
  ADD CONSTRAINT `fk_student_school` FOREIGN KEY (`school_id`) REFERENCES `school` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE;

--
-- Ограничения внешнего ключа таблицы `task_submission`
--
ALTER TABLE `task_submission`
  ADD CONSTRAINT `fk_task_submission_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  ADD CONSTRAINT `fk_task_submission_task` FOREIGN KEY (`school_task_id`) REFERENCES `school_task` (`id`) ON DELETE CASCADE ON UPDATE CASCADE;

--
-- Ограничения внешнего ключа таблицы `user_account`
--
ALTER TABLE `user_account`
  ADD CONSTRAINT `fk_user_account_school` FOREIGN KEY (`school_id`) REFERENCES `school` (`id`) ON DELETE SET NULL ON UPDATE CASCADE,
  ADD CONSTRAINT `fk_user_account_student` FOREIGN KEY (`student_id`) REFERENCES `student` (`id`) ON DELETE SET NULL ON UPDATE CASCADE;
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
