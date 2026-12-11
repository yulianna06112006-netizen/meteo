
import configparser
import csv
import hashlib
import io
import hmac
import json
import os
import socket
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta



DEFAULT_CONFIG = """[database]
host = 127.0.0.1
port = 3306
user = root
password =
database = school_weather

[api]
; Ключ OpenWeather (бесплатный: https://openweathermap.org/api). Без ключа работает режим кеша.
key =
ttl_minutes = 10
timeout_seconds = 8
"""


def load_config(path="config.ini"):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(DEFAULT_CONFIG)
    cp = configparser.ConfigParser()
    cp.read(path, encoding="utf-8")
    return cp



def hash_password(password, salt=None):
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000).hex()
    return f"pbkdf2${salt}${digest}"


def verify_password(password, stored):
    try:
        _, salt, digest = stored.split("$")
        check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000).hex()
        return hmac.compare_digest(check, digest)
    except Exception:
        return False



RANGES = {
    "temperature_c": (-60, 60, "Температура", "°C"),
    "humidity_pct": (0, 100, "Влажность", "%"),
    "pressure_hpa": (870, 1085, "Давление", "гПа"),
    "wind_speed_ms": (0, 60, "Скорость ветра", "м/с"),
    "precipitation_mm": (0, None, "Осадки", "мм"),
}

DT_FORMATS = ["%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S",
              "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d.%m.%Y", "%Y-%m-%d"]


def parse_dt(text):
    text = str(text).strip()
    for fmt in DT_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    raise ValueError(f"Неверный формат даты «{text}». Используйте ДД.ММ.ГГГГ ЧЧ:ММ")


def parse_float(text):
    if text is None or str(text).strip() == "":
        return None
    try:
        return float(str(text).strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"«{text}» не является числом")


def validate_measurement(d):
    errors = []
    if d.get("temperature_c") is None:
        errors.append("Температура обязательна")
    for key, (lo, hi, title, unit) in RANGES.items():
        v = d.get(key)
        if v is None:
            continue
        if lo is not None and v < lo:
            errors.append(f"{title}: {v} {unit} меньше допустимого ({lo} {unit})")
        if hi is not None and v > hi:
            errors.append(f"{title}: {v} {unit} больше допустимого ({hi} {unit})")
    mt = d.get("measured_at")
    if mt is None:
        errors.append("Дата и время измерения обязательны")
    elif mt > datetime.now() + timedelta(minutes=5):
        errors.append("Дата измерения не может быть в будущем")
    return errors


def detect_weather(d):
    wind, prec = d.get("wind_speed_ms"), d.get("precipitation_mm")
    temp, hum = d.get("temperature_c"), d.get("humidity_pct")
    if wind is not None and wind >= 15:
        return "wind"
    if prec is not None and prec > 0 and temp is not None and temp <= 0:
        return "snow"
    if prec is not None and prec > 0 and temp is not None and temp > 0:
        return "rain"
    if prec is not None and prec == 0 and hum is not None:
        return "clear" if hum < 60 else "cloudy"
    return "ndef"


def parse_openweather(payload):
    main, wind = payload["main"], payload.get("wind") or {}
    precip = float((payload.get("rain") or {}).get("1h", 0)) + float((payload.get("snow") or {}).get("1h", 0))
    measured = datetime.fromtimestamp(payload["dt"]).replace(second=0, microsecond=0)
    return {
        "measured_at": measured,
        "temperature_c": float(main["temp"]),
        "humidity_pct": float(main["humidity"]) if "humidity" in main else None,
        "pressure_hpa": float(main["pressure"]) if "pressure" in main else None,
        "wind_speed_ms": float(wind.get("speed", 0)),
        "precipitation_mm": precip,
    }


def local_ip():
    try:
        return socket.gethostbyname(socket.gethostname())
    except Exception:
        return "127.0.0.1"


def fetch_json(url, timeout=8):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))



class DB:

    def __init__(self, cfg):
        import mysql.connector 
        s = cfg["database"]
        self.conn = mysql.connector.connect(
            host=s.get("host", "127.0.0.1"), port=int(s.get("port", 3306)),
            user=s.get("user", "root"), password=s.get("password", ""),
            database=s.get("database", "school_weather"), charset="utf8mb4",
            autocommit=False, connection_timeout=5)
        self.in_tx = False

    def query(self, sql, params=()):
        cur = self.conn.cursor(dictionary=True)
        cur.execute(sql, params)
        rows = cur.fetchall()
        cur.close()
        if not self.in_tx:
            self.conn.commit() 
        return rows

    def one(self, sql, params=()):
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql, params=()):
        cur = self.conn.cursor()
        try:
            cur.execute(sql, params)
            last = cur.lastrowid
        finally:
            cur.close()
        if not self.in_tx:
            self.conn.commit()
        return last

    @contextmanager
    def tx(self):
        self.in_tx = True
        try:
            yield
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        finally:
            self.in_tx = False


MEAS_SORT = {
    "id": "m.id", "station": "s.station_code", "measured_at": "m.measured_at",
    "temperature": "m.temperature_c", "humidity": "m.humidity_pct", "pressure": "m.pressure_hpa",
    "wind": "m.wind_speed_ms", "precip": "m.precipitation_mm", "weather": "w.name",
    "source": "d.name", "status": "m.validation_status",
}

MEAS_SELECT = """SELECT m.id, s.station_code, s.name AS station_name, m.measured_at, m.temperature_c,
       m.humidity_pct, m.pressure_hpa, m.wind_speed_ms, m.precipitation_mm,
       w.name AS weather_name, d.name AS source_name, m.validation_status, m.is_deleted, m.station_id
  FROM measurement m
  JOIN station s ON s.id = m.station_id
  JOIN weather w ON w.id = m.weather_id
  JOIN data_source d ON d.id = m.data_source_id"""


class Service:
    ROLE_TITLES = {"admin": "Администратор", "teacher": "Учитель", "student": "Ученик"}

    def __init__(self, db, cfg=None, ip=None):
        self.db = db
        self.cfg = cfg
        self.ip = ip or local_ip()
        self.user = None

    @property
    def role(self):
        return self.user["role"] if self.user else None

    def require(self, *roles):
        if self.role not in roles:
            raise PermissionError("Недостаточно прав для этого действия")

    def station_allowed(self, station):
        if self.role == "admin":
            return True
        return self.role == "teacher" and station["school_id"] == self.user["school_id"]

    def audit(self, action, entity=None, entity_id=None, details=None, user_id=-1):
        uid = (self.user["id"] if self.user else None) if user_id == -1 else user_id
        self.db.execute(
            "INSERT INTO audit_log (user_account_id, action, entity, entity_id, details, ip_address, created_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (uid, action, entity, entity_id, (details or "")[:255], self.ip, datetime.now()))

    def login(self, login, password):
        login = (login or "").strip()
        if not login or not password:
            return False, "Введите логин и пароль"
        u = self.db.one("SELECT * FROM user_account WHERE login = %s", (login,))
        if u and not u["is_active"]:
            self.audit("login_failed", "user_account", u["id"], "Попытка входа заблокированной учётной записи", None)
            return False, "Учётная запись заблокирована администратором"
        if not u or not verify_password(password, u["password_hash"]):
            self.audit("login_failed", "user_account", u["id"] if u else None, f"Неверные данные для login={login}", None)
            return False, "Неверный логин или пароль"
        self.user = u
        self.audit("login", "user_account", u["id"], "Успешный вход")
        return True, ""

    def stations(self, only_editable=False):
        rows = self.db.query("SELECT id, school_id, station_code, name, latitude, longitude, is_active "
                             "FROM station ORDER BY station_code")
        return [r for r in rows if not only_editable or self.station_allowed(r)]

    def weathers(self):
        return self.db.query("SELECT id, code, name FROM weather ORDER BY name")

    def _meas_where(self, f):
        where, params = [], []
        if not (f.get("show_deleted") and self.role == "admin"):
            where.append("m.is_deleted = 0")
        if f.get("text"):
            like = f"%{f['text']}%"
            where.append("(s.station_code LIKE %s OR s.name LIKE %s OR w.name LIKE %s OR d.name LIKE %s)")
            params += [like, like, like, like]
        if f.get("station_id"):
            where.append("m.station_id = %s")
            params.append(f["station_id"])
        if f.get("weather_id"):
            where.append("m.weather_id = %s")
            params.append(f["weather_id"])
        if f.get("date_from"):
            where.append("m.measured_at >= %s")
            params.append(f["date_from"])
        if f.get("date_to"):
            where.append("m.measured_at < %s")
            params.append(f["date_to"] + timedelta(days=1))
        return (" WHERE " + " AND ".join(where)) if where else "", params

    def count_measurements(self, f):
        w, p = self._meas_where(f)
        return self.db.one("SELECT COUNT(*) AS n FROM measurement m JOIN station s ON s.id = m.station_id "
                           "JOIN weather w ON w.id = m.weather_id JOIN data_source d ON d.id = m.data_source_id" + w, p)["n"]

    def list_measurements(self, f, sort="measured_at", desc=True, limit=50, offset=0):
        w, p = self._meas_where(f)
        order = MEAS_SORT.get(sort, "m.measured_at")
        sql = MEAS_SELECT + w + f" ORDER BY {order} {'DESC' if desc else 'ASC'}, m.id DESC"
        if limit is not None:
            sql += " LIMIT %s OFFSET %s"
            p = p + [limit, offset]
        return self.db.query(sql, p)

    def get_measurement(self, mid):
        return self.db.one("SELECT * FROM measurement WHERE id = %s", (mid,))

    def _source_id(self, source_type):
        r = self.db.one("SELECT id FROM data_source WHERE source_type = %s ORDER BY id LIMIT 1", (source_type,))
        if not r:
            raise ValueError(f"В справочнике data_source нет источника типа «{source_type}»")
        return r["id"]

    def _weather_id(self, code):
        r = self.db.one("SELECT id FROM weather WHERE code = %s", (code,))
        if not r:
            raise ValueError(f"В справочнике weather нет состояния «{code}». Выполните schema_extra.sql")
        return r["id"]

    def _station(self, station_id):
        st = self.db.one("SELECT id, school_id, station_code, name, latitude, longitude, is_active "
                         "FROM station WHERE id = %s", (station_id,))
        if not st:
            raise ValueError("Станция не найдена")
        return st

    def _insert_or_update(self, d, source_id, meas_id=None, status="valid"):
        """Единая точка записи измерения: валидация, дубликаты, определение погоды."""
        errors = validate_measurement(d)
        if errors:
            raise ValueError("\n".join(errors))
        dup = self.db.one("SELECT id FROM measurement WHERE station_id = %s AND measured_at = %s AND id <> %s",
                          (d["station_id"], d["measured_at"], meas_id or 0))
        if dup:
            raise ValueError("Измерение этой станции на указанные дату и время уже существует")
        weather_id = self._weather_id(detect_weather(d))
        vals = (d["station_id"], weather_id, source_id, d["measured_at"], d["temperature_c"], d.get("humidity_pct"),
                d.get("pressure_hpa"), d.get("wind_speed_ms"), d.get("precipitation_mm"))
        with self.db.tx():
            if meas_id:
                self.db.execute(
                    "UPDATE measurement SET station_id=%s, weather_id=%s, data_source_id=%s, measured_at=%s, "
                    "temperature_c=%s, humidity_pct=%s, pressure_hpa=%s, wind_speed_ms=%s, precipitation_mm=%s "
                    "WHERE id=%s", vals + (meas_id,))
                new_id, action = meas_id, "update"
            else:
                new_id = self.db.execute(
                    "INSERT INTO measurement (station_id, weather_id, data_source_id, measured_at, temperature_c, "
                    "humidity_pct, pressure_hpa, wind_speed_ms, precipitation_mm, validation_status, received_at) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", vals + (status, datetime.now()))
                action = "create"
            self.audit(action, "measurement", new_id, f"{d['measured_at']:%d.%m.%Y %H:%M}, t={d['temperature_c']}")
        return new_id

    def save_measurement(self, d, meas_id=None):
        self.require("admin", "teacher")
        if not self.station_allowed(self._station(d["station_id"])):
            raise PermissionError("Можно работать только со станциями своей школы")
        if meas_id:
            old = self.get_measurement(meas_id)
            if not old or not self.station_allowed(self._station(old["station_id"])):
                raise PermissionError("Это измерение принадлежит станции другой школы")
        return self._insert_or_update(d, self._source_id("manual"), meas_id)

    def set_deleted(self, meas_id, deleted):
        self.require("admin", "teacher")
        old = self.get_measurement(meas_id)
        if not old:
            raise ValueError("Измерение не найдено")
        if not self.station_allowed(self._station(old["station_id"])):
            raise PermissionError("Это измерение принадлежит станции другой школы")
        if not deleted:
            self.require("admin")
        with self.db.tx():
            self.db.execute("UPDATE measurement SET is_deleted = %s WHERE id = %s", (1 if deleted else 0, meas_id))
            self.audit("delete" if deleted else "restore", "measurement", meas_id,
                       "Перемещено в корзину" if deleted else "Восстановлено из корзины")

    def import_csv(self, path):
        """Импорт CSV. Обязательные колонки: station_code, measured_at, temperature_c.
        Корректные строки сохраняются одной транзакцией; ошибки попадают в отчёт."""
        self.require("admin", "teacher")
        with open(path, "rb") as fh:
            raw = fh.read()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1251")
        first = next((line for line in text.splitlines() if line.strip()), "")
        delim = ";" if first.count(";") > first.count(",") else ","
        reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delim)
        if reader.fieldnames:
            reader.fieldnames = [name.strip() if name else name for name in reader.fieldnames]
        required = {"station_code", "measured_at", "temperature_c"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError("В файле нет обязательных колонок: " + ", ".join(sorted(missing)))
        stations = {s["station_code"]: s for s in self.stations()}
        report = {"added": 0, "duplicates": 0, "errors": []}
        good, seen = [], set()
        for line, row in enumerate(reader, start=2):
            try:
                st = stations.get((row.get("station_code") or "").strip())
                if not st:
                    raise ValueError(f"станция «{row.get('station_code')}» не найдена")
                if not self.station_allowed(st):
                    raise ValueError("станция другой школы")
                d = {"station_id": st["id"], "measured_at": parse_dt(row["measured_at"])}
                for key in RANGES:
                    d[key] = parse_float(row.get(key))
                err = validate_measurement(d)
                if err:
                    raise ValueError("; ".join(err))
                key = (d["station_id"], d["measured_at"])
                exists = self.db.one("SELECT id FROM measurement WHERE station_id=%s AND measured_at=%s", key)
                if key in seen or exists:
                    report["duplicates"] += 1
                    continue
                seen.add(key)
                good.append(d)
            except ValueError as e:
                report["errors"].append((line, str(e)))
        source_id = self._source_id("manual")
        with self.db.tx(): 
            for d in good:
                self.db.execute(
                    "INSERT INTO measurement (station_id, weather_id, data_source_id, measured_at, temperature_c, "
                    "humidity_pct, pressure_hpa, wind_speed_ms, precipitation_mm, validation_status, received_at) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (d["station_id"], self._weather_id(detect_weather(d)), source_id, d["measured_at"],
                     d["temperature_c"], d["humidity_pct"], d["pressure_hpa"], d["wind_speed_ms"],
                     d["precipitation_mm"], "valid", datetime.now()))
            report["added"] = len(good)
            self.audit("import", "measurement", None,
                       f"Файл {os.path.basename(path)}: добавлено {len(good)}, дубликатов {report['duplicates']}, "
                       f"ошибок {len(report['errors'])}")
        return report

    EXPORT_COLS = [("station_code", "station_code"), ("station_name", "station_name"), ("measured_at", "measured_at"),
                   ("temperature_c", "temperature_c"), ("humidity_pct", "humidity_pct"),
                   ("pressure_hpa", "pressure_hpa"), ("wind_speed_ms", "wind_speed_ms"),
                   ("precipitation_mm", "precipitation_mm"), ("weather_name", "weather"),
                   ("source_name", "source"), ("validation_status", "status")]

    def export_measurements(self, path, f):
        rows = self.list_measurements(f, limit=None)
        data = [{title: _plain(r[key]) for key, title in self.EXPORT_COLS} for r in rows]
        if path.lower().endswith(".json"):
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
        else:
            with open(path, "w", encoding="utf-8-sig", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=[t for _, t in self.EXPORT_COLS], delimiter=";")
                w.writeheader()
                w.writerows(data)
        self.audit("export", "measurement", None, f"{os.path.basename(path)}: {len(data)} строк")
        return len(data)

    def export_measurements_excel(self, path, f):
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment
            from openpyxl.utils import get_column_letter
        except ImportError as exc:
            raise RuntimeError("Для Excel-экспорта установите openpyxl: pip install openpyxl") from exc
        rows = self.list_measurements(f, limit=None)
        wb = Workbook()
        ws = wb.active
        ws.title = "Измерения"
        headers = [title for _, title in self.EXPORT_COLS]
        ws.append(headers)
        for r in rows:
            ws.append([_plain(r[key]) for key, _ in self.EXPORT_COLS])
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="245A81")
            cell.alignment = Alignment(horizontal="center")
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for col in ws.columns:
            letter = get_column_letter(col[0].column)
            width = min(32, max(12, max(len(str(c.value or "")) for c in col) + 2))
            ws.column_dimensions[letter].width = width
        wb.save(path)
        self.audit("export", "measurement", None, f"{os.path.basename(path)}: {len(rows)} строк (XLSX)")
        return len(rows)

    def export_measurements_pdf(self, path, f):
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.enums import TA_CENTER
            from reportlab.lib.units import mm
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        except ImportError as exc:
            raise RuntimeError("Для PDF-экспорта установите reportlab: pip install reportlab") from exc
        rows = self.list_measurements(f, limit=None)
        font_path = None
        candidates = [r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                      "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]
        for candidate in candidates:
            if os.path.exists(candidate):
                font_path = candidate
                break
        font_name = "Helvetica"
        if font_path:
            try:
                pdfmetrics.registerFont(TTFont("SchoolMeteoFont", font_path))
                font_name = "SchoolMeteoFont"
            except Exception:
                pass
        headers = ["Станция", "Дата/время", "t, °C", "Влажн., %", "Давл., гПа", "Ветер, м/с",
                   "Осадки, мм", "Погода", "Источник", "Статус"]
        data = [headers]
        for r in rows:
            data.append([str(_plain(r[k]) if _plain(r[k]) is not None else "") for k in
                         ("station_code", "measured_at", "temperature_c", "humidity_pct", "pressure_hpa",
                          "wind_speed_ms", "precipitation_mm", "weather_name", "source_name", "validation_status")])
        doc = SimpleDocTemplate(path, pagesize=landscape(A4), rightMargin=10*mm, leftMargin=10*mm,
                                topMargin=12*mm, bottomMargin=12*mm)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("SchoolTitle", parent=styles["Title"], fontName=font_name, alignment=TA_CENTER)
        cell_style = ParagraphStyle("SchoolCell", parent=styles["BodyText"], fontName=font_name, fontSize=7, leading=8)
        table_data = [[Paragraph(str(v), cell_style) for v in row] for row in data]
        table = Table(table_data, repeatRows=1, colWidths=[25*mm, 31*mm, 15*mm, 18*mm, 19*mm, 19*mm, 18*mm, 24*mm, 30*mm, 20*mm])
        table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#245A81")),
                                   ("TEXTCOLOR", (0,0), (-1,0), colors.white),
                                   ("GRID", (0,0), (-1,-1), 0.25, colors.grey),
                                   ("VALIGN", (0,0), (-1,-1), "TOP"),
                                   ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#EEF3F7")]),
                                   ("LEFTPADDING", (0,0), (-1,-1), 3), ("RIGHTPADDING", (0,0), (-1,-1), 3)]))
        doc.build([Paragraph("Экспорт измерений — Школьная метеосеть", title_style), Spacer(1, 5*mm),
                   Paragraph(f"Записей: {len(rows)}    Сформировано: {datetime.now():%d.%m.%Y %H:%M}", cell_style),
                   Spacer(1, 3*mm), table])
        self.audit("export", "measurement", None, f"{os.path.basename(path)}: {len(rows)} строк (PDF)")
        return len(rows)
    
    def sync_weather(self, station_id, force=False, fetch=None):
        """Синхронизация с OpenWeather: свежий кеш -> API -> устаревший кеш (офлайн-режим).
        Возвращает (сообщение, id измерения или None)."""
        self.require("admin", "teacher")
        st = self._station(station_id)
        if not self.station_allowed(st):
            raise PermissionError("Можно синхронизировать только станции своей школы")
        src = self.db.one("SELECT id, base_url FROM data_source WHERE name = %s", ("OpenWeather",))
        if not src:
            raise ValueError("В data_source нет источника OpenWeather")
        key = (self.cfg["api"].get("key", "") if self.cfg else "").strip()
        ttl = int(self.cfg["api"].get("ttl_minutes", 10)) if self.cfg else 10
        timeout = int(self.cfg["api"].get("timeout_seconds", 8)) if self.cfg else 8
        request_key = f"openweather:{st['station_code']}"
        cached = self.db.one("SELECT * FROM api_cache WHERE request_key=%s AND status='ok' "
                             "ORDER BY fetched_at DESC, id DESC LIMIT 1", (request_key,))
        now = datetime.now()
        if cached and not force and cached["expires_at"] > now:
            payload, origin = _as_json(cached["response_json"]), "Кеш (ещё актуален)"
        else:
            try:
                if not key:
                    raise RuntimeError("API-ключ не задан в config.ini")
                url = (f"{src['base_url'].rstrip('/')}/data/2.5/weather?lat={st['latitude']}&lon={st['longitude']}"
                       f"&units=metric&appid={key}")
                payload = (fetch or (lambda u: fetch_json(u, timeout)))(url)
                parse_openweather(payload)  
                with self.db.tx():
                    self.db.execute(
                        "INSERT INTO api_cache (data_source_id, station_id, request_key, response_json, status, "
                        "fetched_at, expires_at) VALUES (%s,%s,%s,%s,'ok',%s,%s)",
                        (src["id"], st["id"], request_key, json.dumps(payload, ensure_ascii=False), now,
                         now + timedelta(minutes=ttl)))
                origin = "API OpenWeather (кеш обновлён)"
            except Exception as e:
                if not cached:
                    self.audit("sync_failed", "api_cache", None, f"{st['station_code']}: {e}")
                    raise ValueError(f"API недоступен и в кеше нет данных: {e}")
                payload = _as_json(cached["response_json"])
                origin = f"Кеш от {cached['fetched_at']:%d.%m.%Y %H:%M} (API недоступен: {e})"
        d = parse_openweather(payload)
        d["station_id"] = st["id"]
        try:
            new_id = self._insert_or_update(d, src["id"])
            self.audit("sync", "measurement", new_id, f"{st['station_code']}: {origin}")
            return f"{origin}\nСохранено измерение: {d['measured_at']:%d.%m.%Y %H:%M}, {d['temperature_c']} °C", new_id
        except ValueError as e:
            return f"{origin}\nНе сохранено: {e}", None

    def list_cache(self):
        self.require("admin")
        return self.db.query(
            "SELECT c.id, c.request_key, c.status, c.fetched_at, c.expires_at, d.name AS source_name "
            "FROM api_cache c JOIN data_source d ON d.id = c.data_source_id ORDER BY c.fetched_at DESC, c.id DESC")

    def clear_cache(self):
        self.require("admin")
        with self.db.tx():
            self.db.execute("DELETE FROM api_cache")
            self.audit("cache_clear", "api_cache", None, "Кеш API очищен администратором")

    SUB_SELECT = """SELECT ts.id, t.title, t.instructions, t.due_at, st.student_code,
       CONCAT(st.last_name, ' ', st.first_name) AS student_name, ts.submitted_at, ts.answer_text, ts.score,
       ts.status, st.school_id, ts.student_id, ts.school_task_id
  FROM task_submission ts
  JOIN school_task t ON t.id = ts.school_task_id
  JOIN student st ON st.id = ts.student_id"""

    def list_submissions(self):
        sql, p = self.SUB_SELECT, ()
        if self.role == "student":
            sql += " WHERE ts.student_id = %s"
            p = (self.user["student_id"],)
        elif self.role == "teacher":
            sql += " WHERE st.school_id = %s"
            p = (self.user["school_id"],)
        return self.db.query(sql + " ORDER BY t.due_at DESC, ts.id DESC", p)

    def task_weathers(self, task_id):
        rows = self.db.query("SELECT w.name FROM school_task_weather x JOIN weather w ON w.id = x.weather_id "
                             "WHERE x.school_task_id = %s ORDER BY w.name", (task_id,))
        return [r["name"] for r in rows]

    def _own_submission(self, sub_id):
        s = self.db.one(self.SUB_SELECT + " WHERE ts.id = %s", (sub_id,))
        if not s:
            raise ValueError("Работа не найдена")
        return s

    def grade(self, sub_id, score):
        self.require("admin", "teacher")
        s = self._own_submission(sub_id)
        if self.role == "teacher" and s["school_id"] != self.user["school_id"]:
            raise PermissionError("Можно оценивать только работы учеников своей школы")
        if s["status"] == "assigned" or s["submitted_at"] is None:
            raise ValueError("Ученик ещё не сдал работу")
        if not isinstance(score, int) or not 1 <= score <= 5:
            raise ValueError("Оценка должна быть целым числом от 1 до 5")
        with self.db.tx():
            self.db.execute("UPDATE task_submission SET score=%s, status='checked' WHERE id=%s", (score, sub_id))
            self.audit("grade", "task_submission", sub_id, f"Оценка {score} (было: {s['score']})")

    def submit_answer(self, sub_id, text):
        self.require("student")
        s = self._own_submission(sub_id)
        if s["student_id"] != self.user["student_id"]:
            raise PermissionError("Это чужая работа")
        if s["status"] == "checked":
            raise ValueError("Работа уже оценена, изменение ответа запрещено")
        text = (text or "").strip()
        if not text:
            raise ValueError("Ответ не может быть пустым")
        if len(text) > 5000:
            raise ValueError("Ответ длиннее 5000 символов")
        with self.db.tx():
            self.db.execute("UPDATE task_submission SET answer_text=%s, submitted_at=%s, status='submitted' "
                            "WHERE id=%s", (text, datetime.now(), sub_id))
            self.audit("update", "task_submission", sub_id, "Ученик сохранил ответ")

    def create_task(self, title, instructions, due, weather_ids):
        self.require("teacher")
        title, instructions = (title or "").strip(), (instructions or "").strip()
        if not title or not instructions:
            raise ValueError("Тема и описание задания обязательны")
        if len(title) > 160:
            raise ValueError("Тема не длиннее 160 символов")
        if due is not None and due < datetime.now().date():
            raise ValueError("Срок сдачи не может быть раньше даты создания задания")
        with self.db.tx():
            tid = self.db.execute(
                "INSERT INTO school_task (school_id, title, instructions, assigned_at, due_at) VALUES (%s,%s,%s,%s,%s)",
                (self.user["school_id"], title, instructions, datetime.now().date(), due))
            for wid in weather_ids:
                self.db.execute("INSERT INTO school_task_weather (school_task_id, weather_id) VALUES (%s,%s)", (tid, wid))
            self.db.execute("INSERT INTO task_submission (school_task_id, student_id, status) "
                            "SELECT %s, id, 'assigned' FROM student WHERE school_id = %s", (tid, self.user["school_id"]))
            self.audit("create", "school_task", tid, title)
        return tid

    def list_users(self):
        self.require("admin")
        return self.db.query("SELECT u.id, u.login, u.role, u.is_active, u.created_at, sc.name AS school_name "
                             "FROM user_account u LEFT JOIN school sc ON sc.id = u.school_id ORDER BY u.id")

    def create_user(self, login, password, role, school_id=None, student_id=None):
        self.require("admin")
        login = (login or "").strip()
        if not login:
            raise ValueError("Укажите логин")
        if len(password or "") < 8:
            raise ValueError("Пароль должен содержать не менее 8 символов")
        if role not in self.ROLE_TITLES:
            raise ValueError("Недопустимая роль")
        if role in ("teacher", "student") and not school_id:
            raise ValueError("Для учителя и ученика укажите школу")
        if role == "admin" and (school_id is not None or student_id is not None):
            raise ValueError("Для администратора школа и карточка ученика не указываются")
        if role == "teacher" and student_id is not None:
            raise ValueError("Для учителя карточка ученика не указывается")
        if role == "student":
            if not student_id:
                raise ValueError("Для ученика укажите карточку ученика")
            student = self.db.one("SELECT id, school_id FROM student WHERE id = %s", (student_id,))
            if not student:
                raise ValueError("Карточка ученика не найдена")
            if student["school_id"] != school_id:
                raise ValueError("Ученик должен относиться к выбранной школе")
        if self.db.one("SELECT id FROM user_account WHERE login = %s", (login,)):
            raise ValueError("Пользователь с таким логином уже существует")
        with self.db.tx():
            uid = self.db.execute(
                "INSERT INTO user_account (login, password_hash, role, school_id, student_id, is_active, created_at) "
                "VALUES (%s,%s,%s,%s,%s,1,%s)",
                (login, hash_password(password), role, school_id, student_id, datetime.now()))
            self.audit("create", "user_account", uid, f"Создан пользователь {login} ({role})")
        return uid

    def set_active(self, user_id, active):
        self.require("admin")
        if user_id == self.user["id"]:
            raise ValueError("Нельзя заблокировать собственную учётную запись")
        with self.db.tx():
            self.db.execute("UPDATE user_account SET is_active=%s WHERE id=%s", (1 if active else 0, user_id))
            self.audit("update", "user_account", user_id, "Разблокирован" if active else "Заблокирован")

    def reset_password(self, user_id, password):
        self.require("admin")
        if len(password or "") < 8:
            raise ValueError("Пароль должен содержать не менее 8 символов")
        with self.db.tx():
            self.db.execute("UPDATE user_account SET password_hash=%s WHERE id=%s", (hash_password(password), user_id))
            self.audit("update", "user_account", user_id, "Пароль сброшен администратором")

    def delete_user(self, user_id):
        """Удаляет учётную запись; исторические записи аудита сохраняются с user_account_id=NULL."""
        self.require("admin")
        if user_id == self.user["id"]:
            raise ValueError("Нельзя удалить собственную учётную запись")
        target = self.db.one("SELECT id, login FROM user_account WHERE id=%s", (user_id,))
        if not target:
            raise ValueError("Пользователь не найден")
        with self.db.tx():
            self.audit("delete", "user_account", user_id, f"Удалена учётная запись {target['login']}")
            self.db.execute("DELETE FROM user_account WHERE id=%s", (user_id,))

    def list_students(self):
        return self.db.query("SELECT id, school_id, student_code, CONCAT(last_name, ' ', first_name) AS full_name "
                             "FROM student ORDER BY student_code")

    def list_schools(self):
        return self.db.query("SELECT id, name, city FROM school ORDER BY name")

    def list_audit(self, text="", limit=500):
        self.require("admin")
        sql = ("SELECT a.id, a.created_at, COALESCE(u.login, '—') AS login, a.action, a.entity, a.entity_id, "
               "a.details, a.ip_address FROM audit_log a LEFT JOIN user_account u ON u.id = a.user_account_id")
        p = []
        if text:
            sql += " WHERE u.login LIKE %s OR a.action LIKE %s OR a.details LIKE %s OR a.entity LIKE %s"
            p = [f"%{text}%"] * 4
        return self.db.query(sql + " ORDER BY a.created_at DESC, a.id DESC LIMIT %s", p + [limit])


def _plain(v):
    if isinstance(v, datetime):
        return v.strftime("%d.%m.%Y %H:%M")
    return "" if v is None else str(v)


def _as_json(v):
    return json.loads(v) if isinstance(v, (str, bytes, bytearray)) else v
