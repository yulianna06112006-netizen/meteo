import os
import subprocess
import threading
import time
from datetime import datetime, timedelta


def create_backup(cfg, base_dir=None):
    db = cfg["database"]
    settings = cfg["backup"] if cfg.has_section("backup") else {}
    folder = settings.get("directory", "backups")
    if not os.path.isabs(folder):
        folder = os.path.join(base_dir or os.path.dirname(os.path.abspath(__file__)), folder)
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = os.path.join(folder, f"{db.get('database', 'school_weather')}_{stamp}.sql")
    executable = settings.get("mysqldump", "mysqldump").strip() or "mysqldump"
    cmd = [executable, f"--host={db.get('host', '127.0.0.1')}", f"--port={db.get('port', '3306')}",
           f"--user={db.get('user', 'root')}", "--single-transaction", "--routines", "--triggers",
           "--default-character-set=utf8mb4", db.get("database", "school_weather")]
    env = os.environ.copy()
    password = db.get("password", "")
    if password:
        env["MYSQL_PWD"] = password
    try:
        with open(target, "wb") as out:
            result = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, env=env, check=False)
        if result.returncode != 0:
            try:
                os.remove(target)
            except OSError:
                pass
            raise RuntimeError(result.stderr.decode("utf-8", errors="replace").strip() or
                               f"mysqldump завершился с кодом {result.returncode}")
        if os.path.getsize(target) == 0:
            os.remove(target)
            raise RuntimeError("mysqldump создал пустой файл")
    except FileNotFoundError as exc:
        raise RuntimeError("Не найден mysqldump. Добавьте папку MySQL\\bin в PATH или укажите backup.mysqldump в config.ini") from exc

    retention = int(settings.get("retention_days", "30"))
    cutoff = time.time() - max(1, retention) * 86400
    for name in os.listdir(folder):
        if name.endswith(".sql") and name.startswith(db.get("database", "school_weather") + "_"):
            path = os.path.join(folder, name)
            try:
                if os.path.getmtime(path) < cutoff:
                    os.remove(path)
            except OSError:
                pass
    return target


class BackupScheduler:
    def __init__(self, cfg, base_dir=None, logger=None):
        self.cfg, self.base_dir, self.logger = cfg, base_dir, logger
        self.stop_event = threading.Event()
        self.thread = None

    def start(self):
        settings = self.cfg["backup"] if self.cfg.has_section("backup") else {}
        if settings.getboolean("enabled", fallback=False) and (self.thread is None or not self.thread.is_alive()):
            self.thread = threading.Thread(target=self._run, name="SchoolMeteoBackup", daemon=True)
            self.thread.start()

    def stop(self):
        self.stop_event.set()

    def _run(self):
        settings = self.cfg["backup"]
        run_time = settings.get("time", "02:00")
        try:
            hour, minute = map(int, run_time.split(":"))
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError
        except ValueError:
            if self.logger:
                self.logger.error("Неверное backup.time=%r; используется 02:00", run_time)
            hour, minute = 2, 0
        last_date = None
        while not self.stop_event.is_set():
            now = datetime.now()
            if now.hour == hour and now.minute == minute and last_date != now.date():
                try:
                    path = create_backup(self.cfg, self.base_dir)
                    if self.logger:
                        self.logger.info("Автоматическая резервная копия создана: %s", path)
                except Exception:
                    if self.logger:
                        self.logger.exception("Не удалось создать автоматическую резервную копию")
                last_date = now.date()
            self.stop_event.wait(20)
