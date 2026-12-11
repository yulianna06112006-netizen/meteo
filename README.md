# «Школьная метеосеть» — настольное приложение

Приложение на Python/Tkinter с MySQL 8.0. Бизнес-логика отделена от интерфейса.

## 1. Требования

- Windows 10/11 (Tkinter входит в стандартную поставку Python); Python 3.10+.
- MySQL 8.0.16+ (InnoDB, `utf8mb4`; CHECK constraints должны поддерживаться).
- Пакет `mysql-connector-python`.
- Для получения свежей погоды — ключ OpenWeather. Без ключа приложение использует доступный кеш.

Установка зависимости:

```bash
python -m pip install -r requirements.txt
```
