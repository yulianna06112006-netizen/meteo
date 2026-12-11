import os
import sys
import logging
from logging.handlers import RotatingFileHandler
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

import core
import backup

PAGE_SIZE = 50


def app_directory():
    return os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))


STATUS_RU = {"assigned": "Не сдано", "submitted": "Сдано", "checked": "Оценено"}


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%d.%m.%Y %H:%M")
    if isinstance(v, float) or v.__class__.__name__ == "Decimal":
        return str(v).replace(".", ",")
    if hasattr(v, "strftime"):
        return v.strftime("%d.%m.%Y")
    return str(v)


class Table(ttk.Frame):

    def __init__(self, parent, columns, on_sort=None, height=14):
        super().__init__(parent)
        self.columns, self.on_sort, self._sort_state = columns, on_sort, {}
        self.tree = ttk.Treeview(self, columns=[c[0] for c in columns], show="headings", height=height,
                                 selectmode="browse")
        for key, title, width in columns:
            self.tree.heading(key, text=title, command=lambda k=key: self._clicked(k))
            self.tree.column(key, width=width, minwidth=50, anchor="w")
        vs = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hs = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.tree.tag_configure("deleted", foreground="#999999")

    def _clicked(self, key):
        desc = not self._sort_state.get(key, False)
        self._sort_state = {key: desc}
        if self.on_sort:
            self.on_sort(key, desc)
        else:  # клиентская сортировка
            items = [(self.tree.set(i, key), i) for i in self.tree.get_children("")]

            def keyf(x):
                try:
                    return (0, float(x[0].replace(",", ".")))
                except ValueError:
                    return (1, x[0].lower())
            items.sort(key=keyf, reverse=desc)
            for idx, (_, iid) in enumerate(items):
                self.tree.move(iid, "", idx)

    def fill(self, rows):
        """rows: список (iid, значения, тег|None)."""
        self.tree.delete(*self.tree.get_children(""))
        for iid, values, tag in rows:
            self.tree.insert("", "end", iid=str(iid), values=[fmt(v) for v in values], tags=(tag,) if tag else ())

    def selected(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None


class LoginWindow(tk.Tk):
    def __init__(self, svc):
        super().__init__()
        self.svc, self.success = svc, False
        self.title("Школьная метеосеть — вход")
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=24)
        frm.pack()
        ttk.Label(frm, text="Школьная метеосеть", font=("Segoe UI", 16, "bold")).grid(row=0, column=0, columnspan=2, pady=(0, 12))
        ttk.Label(frm, text="Логин").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Label(frm, text="Пароль").grid(row=2, column=0, sticky="w", pady=4)
        self.login_var, self.pw_var = tk.StringVar(), tk.StringVar()
        e1 = ttk.Entry(frm, textvariable=self.login_var, width=28)
        e2 = ttk.Entry(frm, textvariable=self.pw_var, show="•", width=28)
        e1.grid(row=1, column=1, padx=(8, 0))
        e2.grid(row=2, column=1, padx=(8, 0))
        self.msg = ttk.Label(frm, text="", foreground="#b00020")
        self.msg.grid(row=3, column=0, columnspan=2, pady=6)
        ttk.Button(frm, text="Войти", command=self.do_login).grid(row=4, column=0, columnspan=2, sticky="ew")
        ttk.Label(frm, text="Демо: admin / Admin123!   teacher1 / Teacher123!\nstudent1 / Student123!",
                  foreground="#666666", justify="center").grid(row=5, column=0, columnspan=2, pady=(12, 0))
        self.bind("<Return>", lambda e: self.do_login())
        e1.focus()
        self.eval("tk::PlaceWindow . center")

    def do_login(self):
        ok, msg = self.svc.login(self.login_var.get(), self.pw_var.get())
        if ok:
            self.success = True
            self.destroy()
        else:
            self.msg.config(text=msg)
            self.pw_var.set("")


class MeasurementDialog(tk.Toplevel):
    FIELDS = [("temperature_c", "Температура, °C *"), ("humidity_pct", "Влажность, %"),
              ("pressure_hpa", "Давление, гПа"), ("wind_speed_ms", "Скорость ветра, м/с"),
              ("precipitation_mm", "Осадки, мм")]

    def __init__(self, parent, svc, meas=None):
        super().__init__(parent)
        self.svc, self.meas, self.result = svc, meas, None
        self.title("Изменить измерение" if meas else "Новое измерение")
        self.transient(parent)
        self.grab_set()
        self.resizable(False, False)
        frm = ttk.Frame(self, padding=16)
        frm.pack()
        self.stations = svc.stations(only_editable=True)
        ttk.Label(frm, text="Станция *").grid(row=0, column=0, sticky="w", pady=3)
        self.st_var = tk.StringVar()
        self.cb = ttk.Combobox(frm, textvariable=self.st_var, state="readonly", width=34,
                               values=[f"{s['station_code']} — {s['name']}" for s in self.stations])
        self.cb.grid(row=0, column=1, pady=3)
        ttk.Label(frm, text="Дата и время *").grid(row=1, column=0, sticky="w", pady=3)
        self.dt_var = tk.StringVar(value=datetime.now().strftime("%d.%m.%Y %H:%M"))
        ttk.Entry(frm, textvariable=self.dt_var, width=37).grid(row=1, column=1, pady=3)
        self.vars = {}
        for i, (key, title) in enumerate(self.FIELDS, start=2):
            ttk.Label(frm, text=title).grid(row=i, column=0, sticky="w", pady=3)
            self.vars[key] = tk.StringVar()
            ttk.Entry(frm, textvariable=self.vars[key], width=37).grid(row=i, column=1, pady=3)
        ttk.Label(frm, text="Формат даты: ДД.ММ.ГГГГ ЧЧ:ММ. Погодное состояние определяется автоматически.",
                  foreground="#666666", wraplength=380).grid(row=8, column=0, columnspan=2, pady=(6, 8))
        bar = ttk.Frame(frm)
        bar.grid(row=9, column=0, columnspan=2, sticky="e")
        ttk.Button(bar, text="Сохранить", command=self.save).pack(side="left", padx=4)
        ttk.Button(bar, text="Отмена", command=self.destroy).pack(side="left")
        if meas:
            for i, s in enumerate(self.stations):
                if s["id"] == meas["station_id"]:
                    self.cb.current(i)
            self.dt_var.set(meas["measured_at"].strftime("%d.%m.%Y %H:%M"))
            for key in self.vars:
                if meas[key] is not None:
                    self.vars[key].set(str(meas[key]).replace(".", ","))
        elif self.stations:
            self.cb.current(0)
        self.bind("<Return>", lambda e: self.save())
        self.bind("<Escape>", lambda e: self.destroy())

    def save(self):
        try:
            if self.cb.current() < 0:
                raise ValueError("Выберите станцию")
            d = {"station_id": self.stations[self.cb.current()]["id"], "measured_at": core.parse_dt(self.dt_var.get())}
            for key, var in self.vars.items():
                d[key] = core.parse_float(var.get())
            self.result = self.svc.save_measurement(d, self.meas["id"] if self.meas else None)
            self.destroy()
        except (ValueError, PermissionError) as e:
            messagebox.showwarning("Проверьте данные", str(e), parent=self)


class TextDialog(tk.Toplevel):

    def __init__(self, parent, title, initial="", readonly=False, ok_text="Сохранить"):
        super().__init__(parent)
        self.title(title)
        self.transient(parent)
        self.grab_set()
        self.result = None
        self.text = tk.Text(self, width=70, height=16, wrap="word")
        self.text.pack(padx=10, pady=10, fill="both", expand=True)
        self.text.insert("1.0", initial)
        if readonly:
            self.text.config(state="disabled")
        bar = ttk.Frame(self)
        bar.pack(pady=(0, 10))
        if not readonly:
            ttk.Button(bar, text=ok_text, command=self.ok).pack(side="left", padx=4)
        ttk.Button(bar, text="Закрыть" if readonly else "Отмена", command=self.destroy).pack(side="left")

    def ok(self):
        self.result = self.text.get("1.0", "end").strip()
        self.destroy()


class TaskDialog(tk.Toplevel):
    def __init__(self, parent, svc):
        super().__init__(parent)
        self.svc, self.created = svc, False
        self.title("Создать задание")
        self.transient(parent)
        self.grab_set()
        frm = ttk.Frame(self, padding=14)
        frm.pack()
        ttk.Label(frm, text="Тема * (до 160 символов)").grid(row=0, column=0, sticky="w")
        self.title_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.title_var, width=60).grid(row=1, column=0, columnspan=2, pady=(0, 6))
        ttk.Label(frm, text="Описание *").grid(row=2, column=0, sticky="w")
        self.desc = tk.Text(frm, width=60, height=6, wrap="word")
        self.desc.grid(row=3, column=0, columnspan=2, pady=(0, 6))
        ttk.Label(frm, text="Срок сдачи (ДД.ММ.ГГГГ)").grid(row=4, column=0, sticky="w")
        self.due_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.due_var, width=20).grid(row=4, column=1, sticky="w")
        ttk.Label(frm, text="Погодные состояния (Ctrl — несколько)").grid(row=5, column=0, sticky="w", pady=(6, 0))
        self.weathers = svc.weathers()
        self.lb = tk.Listbox(frm, selectmode="multiple", height=5, exportselection=False)
        for w in self.weathers:
            self.lb.insert("end", w["name"])
        self.lb.grid(row=6, column=0, columnspan=2, sticky="ew")
        bar = ttk.Frame(frm)
        bar.grid(row=7, column=0, columnspan=2, pady=(10, 0))
        ttk.Button(bar, text="Создать", command=self.save).pack(side="left", padx=4)
        ttk.Button(bar, text="Отмена", command=self.destroy).pack(side="left")

    def save(self):
        try:
            due = core.parse_dt(self.due_var.get()).date() if self.due_var.get().strip() else None
            ids = [self.weathers[i]["id"] for i in self.lb.curselection()]
            self.svc.create_task(self.title_var.get(), self.desc.get("1.0", "end"), due, ids)
            self.created = True
            self.destroy()
        except (ValueError, PermissionError) as e:
            messagebox.showwarning("Проверьте данные", str(e), parent=self)


class UserDialog(tk.Toplevel):
    def __init__(self, parent, svc):
        super().__init__(parent)
        self.svc, self.created = svc, False
        self.title("Новый пользователь")
        self.transient(parent)
        self.grab_set()
        frm = ttk.Frame(self, padding=14)
        frm.pack()
        self.schools, self.students = svc.list_schools(), svc.list_students()
        self.login, self.pw, self.role = tk.StringVar(), tk.StringVar(), tk.StringVar(value="teacher")
        for r, (t, v, show) in enumerate([("Логин", self.login, ""), ("Пароль (от 8 символов)", self.pw, "•")]):
            ttk.Label(frm, text=t).grid(row=r, column=0, sticky="w", pady=3)
            ttk.Entry(frm, textvariable=v, show=show, width=30).grid(row=r, column=1, pady=3)
        ttk.Label(frm, text="Роль").grid(row=2, column=0, sticky="w", pady=3)
        ttk.Combobox(frm, textvariable=self.role, state="readonly", width=28,
                     values=["admin", "teacher", "student"]).grid(row=2, column=1, pady=3)
        ttk.Label(frm, text="Школа").grid(row=3, column=0, sticky="w", pady=3)
        self.sc = ttk.Combobox(frm, state="readonly", width=28,
                               values=["—"] + [f"{s['name']} ({s['city']})" for s in self.schools])
        self.sc.current(0)
        self.sc.grid(row=3, column=1, pady=3)
        ttk.Label(frm, text="Ученик (для роли student)").grid(row=4, column=0, sticky="w", pady=3)
        self.stc = ttk.Combobox(frm, state="readonly", width=28,
                                values=["—"] + [f"{s['student_code']} {s['full_name']}" for s in self.students])
        self.stc.current(0)
        self.stc.grid(row=4, column=1, pady=3)
        bar = ttk.Frame(frm)
        bar.grid(row=5, column=0, columnspan=2, pady=(10, 0))
        ttk.Button(bar, text="Создать", command=self.save).pack(side="left", padx=4)
        ttk.Button(bar, text="Отмена", command=self.destroy).pack(side="left")

    def save(self):
        try:
            sc = self.schools[self.sc.current() - 1]["id"] if self.sc.current() > 0 else None
            st = self.students[self.stc.current() - 1]["id"] if self.stc.current() > 0 else None
            self.svc.create_user(self.login.get(), self.pw.get(), self.role.get(), sc, st)
            self.created = True
            self.destroy()
        except (ValueError, PermissionError) as e:
            messagebox.showwarning("Проверьте данные", str(e), parent=self)


class MainWindow(tk.Tk):
    def __init__(self, svc):
        super().__init__()
        self.svc = svc
        self.title("Школьная метеосеть")
        self.geometry("1180x720")
        self.minsize(1024, 768) 
        self.page, self.total = 0, 0
        self.sort, self.desc = "measured_at", True
        self.filters = {}

        top = ttk.Frame(self, padding=(10, 6))
        top.pack(fill="x")
        who = f"{svc.user['login']} — {svc.ROLE_TITLES[svc.role]}"
        ttk.Label(top, text="Школьная метеосеть", font=("Segoe UI", 13, "bold")).pack(side="left")
        ttk.Button(top, text="Выйти", command=self.logout).pack(side="right")
        ttk.Label(top, text=who).pack(side="right", padx=12)

        self.status = ttk.Label(self, text="Готово", anchor="w", relief="sunken", padding=(8, 2))
        self.status.pack(fill="x", side="bottom")
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=10, pady=(0, 4))
        self.logged_out = False
        self._toast_job = None

        self.build_measurements()
        self.build_tasks()
        if svc.role in ("admin", "teacher"):
            self.build_sync()
        if svc.role == "admin":
            self.build_users()
            self.build_audit()
            self.build_cache()
            self.build_backups()

        self.bind("<Control-f>", lambda e: (self.nb.select(0), self.search_entry.focus()))
        self.bind("<Control-e>", lambda e: self.export())
        self.bind("<Control-s>", lambda e: self.toast("Данные сохраняются в БД сразу после каждого действия"))
        self.bind("<F5>", lambda e: self.guard(self.refresh_all)())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.refresh_all()

    def toast(self, msg, error=False):
        self.status.config(text=msg, foreground="#b00020" if error else "#1b5e20")
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self._toast_job = self.after(5000, lambda: self.status.config(text="Готово", foreground="black"))

    def guard(self, func):
        def wrapper(*a, **kw):
            try:
                return func(*a, **kw)
            except (ValueError, PermissionError) as e:
                logging.warning("Операция отклонена: %s", e)
                messagebox.showwarning("Действие не выполнено", str(e), parent=self)
                self.toast(str(e).split("\n")[0], error=True)
            except Exception as e:  # ошибки БД и т.п.
                logging.exception("Ошибка обработчика %s", getattr(func, "__name__", repr(func)))
                messagebox.showerror("Ошибка", f"{type(e).__name__}: {e}", parent=self)
                self.toast("Ошибка выполнения операции", error=True)
        return wrapper

    def logout(self):
        self.svc.audit("logout", "user_account", self.svc.user["id"], "Выход из системы")
        self.logged_out = True
        self.destroy()

    def refresh_all(self):
        self.guard(self.load_measurements)()
        self.guard(self.load_tasks)()
        if self.svc.role == "admin":
            self.guard(self.load_users)()
            self.guard(self.load_audit)()
            self.guard(self.load_cache)()

    def build_measurements(self):
        tab = ttk.Frame(self.nb, padding=6)
        self.nb.add(tab, text="Измерения")
        bar = ttk.Frame(tab)
        bar.pack(fill="x")
        self.stations = self.svc.stations()
        self.weathers = self.svc.weathers()
        self.f_text, self.f_from, self.f_to = tk.StringVar(), tk.StringVar(), tk.StringVar()
        ttk.Label(bar, text="Поиск").grid(row=0, column=0, sticky="w")
        self.search_entry = ttk.Entry(bar, textvariable=self.f_text, width=22)
        self.search_entry.grid(row=1, column=0, padx=(0, 6))
        ttk.Label(bar, text="Станция").grid(row=0, column=1, sticky="w")
        self.f_station = ttk.Combobox(bar, state="readonly", width=24,
                                      values=["Все"] + [f"{s['station_code']} — {s['name']}" for s in self.stations])
        self.f_station.current(0)
        self.f_station.grid(row=1, column=1, padx=(0, 6))
        ttk.Label(bar, text="С даты").grid(row=0, column=2, sticky="w")
        ttk.Entry(bar, textvariable=self.f_from, width=12).grid(row=1, column=2, padx=(0, 6))
        ttk.Label(bar, text="По дату").grid(row=0, column=3, sticky="w")
        ttk.Entry(bar, textvariable=self.f_to, width=12).grid(row=1, column=3, padx=(0, 6))
        ttk.Label(bar, text="Погода").grid(row=0, column=4, sticky="w")
        self.f_weather = ttk.Combobox(bar, state="readonly", width=16, values=["Все"] + [w["name"] for w in self.weathers])
        self.f_weather.current(0)
        self.f_weather.grid(row=1, column=4, padx=(0, 6))
        self.f_deleted = tk.BooleanVar()
        if self.svc.role == "admin":
            ttk.Checkbutton(bar, text="Корзина", variable=self.f_deleted, command=self.apply_filters).grid(row=1, column=5, padx=4)
        ttk.Button(bar, text="Найти", command=self.apply_filters).grid(row=1, column=6, padx=2)
        ttk.Button(bar, text="Сбросить", command=self.reset_filters).grid(row=1, column=7, padx=2)
        self.search_entry.bind("<Return>", lambda e: self.apply_filters())

        cols = [("id", "№", 50), ("station", "Станция", 90), ("measured_at", "Дата и время", 125),
                ("temperature", "t, °C", 70), ("humidity", "Влажн., %", 80), ("pressure", "Давл., гПа", 85),
                ("wind", "Ветер, м/с", 80), ("precip", "Осадки, мм", 85), ("weather", "Погода", 120),
                ("source", "Источник", 150), ("status", "Статус", 80)]
        self.mt = Table(tab, cols, on_sort=self.sort_by, height=16)
        self.mt.pack(fill="both", expand=True, pady=6)

        pager = ttk.Frame(tab)
        pager.pack(fill="x")
        ttk.Button(pager, text="◀", width=3, command=lambda: self.change_page(-1)).pack(side="left")
        self.page_lbl = ttk.Label(pager, text="")
        self.page_lbl.pack(side="left", padx=8)
        ttk.Button(pager, text="▶", width=3, command=lambda: self.change_page(1)).pack(side="left")

        acts = ttk.Frame(tab)
        acts.pack(fill="x", pady=(6, 0))
        can_edit = self.svc.role in ("admin", "teacher")
        if can_edit:
            ttk.Button(acts, text="Добавить", command=self.guard(self.add_meas)).pack(side="left", padx=2)
            ttk.Button(acts, text="Изменить", command=self.guard(self.edit_meas)).pack(side="left", padx=2)
            ttk.Button(acts, text="Удалить", command=self.guard(self.delete_meas)).pack(side="left", padx=2)
            if self.svc.role == "admin":
                ttk.Button(acts, text="Восстановить", command=self.guard(self.restore_meas)).pack(side="left", padx=2)
            ttk.Button(acts, text="Импорт CSV…", command=self.guard(self.import_csv)).pack(side="left", padx=(14, 2))
        ttk.Button(acts, text="Экспорт XLSX/PDF/CSV/JSON… (Ctrl+E)", command=self.guard(self.export)).pack(side="left", padx=2)
        ttk.Button(acts, text="График температуры", command=self.guard(self.chart)).pack(side="left", padx=2)
        ttk.Button(acts, text="Обновить (F5)", command=self.guard(self.refresh_all)).pack(side="right", padx=2)

    def current_filters(self):
        f = {"text": self.f_text.get().strip(), "show_deleted": self.f_deleted.get()}
        if self.f_station.current() > 0:
            f["station_id"] = self.stations[self.f_station.current() - 1]["id"]
        if self.f_weather.current() > 0:
            f["weather_id"] = self.weathers[self.f_weather.current() - 1]["id"]
        if self.f_from.get().strip():
            f["date_from"] = core.parse_dt(self.f_from.get())
        if self.f_to.get().strip():
            f["date_to"] = core.parse_dt(self.f_to.get())
        return f

    def apply_filters(self):
        self.page = 0
        self.guard(self.load_measurements)()

    def reset_filters(self):
        self.f_text.set("")
        self.f_from.set("")
        self.f_to.set("")
        self.f_station.current(0)
        self.f_weather.current(0)
        self.f_deleted.set(False)
        self.apply_filters()

    def sort_by(self, key, desc):
        self.sort, self.desc, self.page = key, desc, 0
        self.guard(self.load_measurements)()

    def change_page(self, delta):
        pages = max(1, -(-self.total // PAGE_SIZE))
        self.page = min(max(0, self.page + delta), pages - 1)
        self.guard(self.load_measurements)()

    def load_measurements(self):
        self.filters = self.current_filters()
        self.total = self.svc.count_measurements(self.filters)
        pages = max(1, -(-self.total // PAGE_SIZE))
        self.page = min(self.page, pages - 1)
        rows = self.svc.list_measurements(self.filters, self.sort, self.desc, PAGE_SIZE, self.page * PAGE_SIZE)
        self.mt.fill([(r["id"], [r["id"], r["station_code"], r["measured_at"], r["temperature_c"], r["humidity_pct"],
                                 r["pressure_hpa"], r["wind_speed_ms"], r["precipitation_mm"], r["weather_name"],
                                 r["source_name"], r["validation_status"]], "deleted" if r["is_deleted"] else None)
                      for r in rows])
        self.page_lbl.config(text=f"Страница {self.page + 1} из {pages}  •  всего записей: {self.total}")

    def add_meas(self):
        dlg = MeasurementDialog(self, self.svc)
        self.wait_window(dlg)
        if dlg.result:
            self.toast("Измерение добавлено")
            self.load_measurements()

    def edit_meas(self):
        mid = self.mt.selected()
        if not mid:
            raise ValueError("Выберите измерение в таблице")
        dlg = MeasurementDialog(self, self.svc, self.svc.get_measurement(mid))
        self.wait_window(dlg)
        if dlg.result:
            self.toast("Измерение изменено")
            self.load_measurements()

    def delete_meas(self):
        mid = self.mt.selected()
        if not mid:
            raise ValueError("Выберите измерение в таблице")
        if messagebox.askyesno("Удаление", "Переместить измерение в корзину?", parent=self):
            self.svc.set_deleted(mid, True)
            self.toast("Измерение перемещено в корзину")
            self.load_measurements()

    def restore_meas(self):
        mid = self.mt.selected()
        if not mid:
            raise ValueError("Выберите измерение (включите «Корзина»)")
        self.svc.set_deleted(mid, False)
        self.toast("Измерение восстановлено")
        self.load_measurements()

    def import_csv(self):
        path = filedialog.askopenfilename(parent=self, title="Файл импорта",
                                          filetypes=[("CSV", "*.csv"), ("Все файлы", "*.*")])
        if not path:
            return
        r = self.svc.import_csv(path)
        lines = [f"Добавлено записей: {r['added']}", f"Пропущено дубликатов: {r['duplicates']}",
                 f"Строк с ошибками: {len(r['errors'])}"]
        lines += [f"  строка {n}: {m}" for n, m in r["errors"]]
        TextDialog(self, "Отчёт об импорте", "\n".join(lines), readonly=True)
        self.toast(f"Импорт завершён: добавлено {r['added']}")
        self.load_measurements()

    def export(self):
        path = filedialog.asksaveasfilename(parent=self, title="Сохранить экспорт", defaultextension=".xlsx",
                                            filetypes=[("Excel", "*.xlsx"), ("PDF", "*.pdf"),
                                                       ("CSV", "*.csv"), ("JSON", "*.json")])
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        if ext == ".xlsx":
            n = self.svc.export_measurements_excel(path, self.current_filters())
        elif ext == ".pdf":
            n = self.svc.export_measurements_pdf(path, self.current_filters())
        else:
            n = self.svc.export_measurements(path, self.current_filters())
        self.toast(f"Экспортировано строк: {n}")

    def chart(self):
        rows = self.svc.list_measurements(self.current_filters(), "measured_at", False, 500, 0)
        pts = [(r["measured_at"], float(r["temperature_c"])) for r in rows if r["measured_at"] is not None]
        if len(pts) < 2:
            raise ValueError("Для графика нужно минимум две записи (измените фильтры)")
        win = tk.Toplevel(self)
        win.title("График температуры")
        W, H, P = 760, 380, 50
        cv = tk.Canvas(win, width=W, height=H, bg="white")
        cv.pack(padx=10, pady=10)
        t0, t1 = pts[0][0].timestamp(), pts[-1][0].timestamp()
        vmin, vmax = min(v for _, v in pts), max(v for _, v in pts)
        if vmax == vmin:
            vmax += 1
        X = lambda t: P + (t - t0) / ((t1 - t0) or 1) * (W - 2 * P)
        Y = lambda v: H - P - (v - vmin) / (vmax - vmin) * (H - 2 * P)
        cv.create_line(P, P // 2, P, H - P, fill="#888")
        cv.create_line(P, H - P, W - P // 2, H - P, fill="#888")
        for i in range(5):
            v = vmin + (vmax - vmin) * i / 4
            cv.create_text(P - 6, Y(v), text=f"{v:.1f}".replace(".", ","), anchor="e", font=("Segoe UI", 8))
            cv.create_line(P, Y(v), W - P // 2, Y(v), fill="#eee")
        coords = [c for t, v in pts for c in (X(t.timestamp()), Y(v))]
        cv.create_line(*coords, fill="#1565c0", width=2)
        for t, v in pts[:200]:
            cv.create_oval(X(t.timestamp()) - 2, Y(v) - 2, X(t.timestamp()) + 2, Y(v) + 2, fill="#1565c0", outline="")
        cv.create_text(P, H - P + 14, text=pts[0][0].strftime("%d.%m.%Y %H:%M"), anchor="w", font=("Segoe UI", 8))
        cv.create_text(W - P // 2, H - P + 14, text=pts[-1][0].strftime("%d.%m.%Y %H:%M"), anchor="e", font=("Segoe UI", 8))
        cv.create_text(W // 2, 14, text=f"Температура, °C (точек: {len(pts)})", font=("Segoe UI", 10, "bold"))

    def build_tasks(self):
        tab = ttk.Frame(self.nb, padding=6)
        self.nb.add(tab, text="Задания" if self.svc.role == "student" else "Задания и работы")
        cols = [("id", "№", 45), ("title", "Задание", 230), ("student", "Ученик", 150), ("due", "Срок", 90),
                ("submitted", "Сдано", 120), ("score", "Оценка", 60), ("status", "Статус", 90)]
        self.tt = Table(tab, cols, height=10)
        self.tt.pack(fill="both", expand=True)
        self.tt.tree.bind("<<TreeviewSelect>>", lambda e: self.show_task_detail())
        self.detail = tk.Text(tab, height=8, wrap="word", state="disabled", background="#fafafa")
        self.detail.pack(fill="x", pady=6)
        bar = ttk.Frame(tab)
        bar.pack(fill="x")
        if self.svc.role == "student":
            ttk.Button(bar, text="Сдать / изменить ответ", command=self.guard(self.submit)).pack(side="left", padx=2)
        else:
            ttk.Button(bar, text="Оценить (1–5)", command=self.guard(self.grade)).pack(side="left", padx=2)
        if self.svc.role == "teacher":
            ttk.Button(bar, text="Создать задание", command=self.guard(self.new_task)).pack(side="left", padx=2)

    def load_tasks(self):
        self.subs = {r["id"]: r for r in self.svc.list_submissions()}
        self.tt.fill([(r["id"], [r["id"], r["title"], r["student_name"], r["due_at"], r["submitted_at"],
                                 r["score"], STATUS_RU.get(r["status"], r["status"])], None)
                      for r in self.subs.values()])
        self.show_task_detail()

    def show_task_detail(self):
        sid = self.tt.selected()
        self.detail.config(state="normal")
        self.detail.delete("1.0", "end")
        if sid and sid in self.subs:
            r = self.subs[sid]
            weathers = ", ".join(self.svc.task_weathers(r["school_task_id"])) or "не указаны"
            self.detail.insert("1.0", f"Задание: {r['title']}\n{r['instructions']}\n"
                                      f"Погодные состояния: {weathers}\n\n"
                                      f"Ответ ученика ({r['student_name']}): {r['answer_text'] or '— не сдано —'}")
        self.detail.config(state="disabled")

    def submit(self):
        sid = self.tt.selected()
        if not sid:
            raise ValueError("Выберите задание")
        dlg = TextDialog(self, "Ответ на задание", self.subs[sid]["answer_text"] or "", ok_text="Сдать")
        self.wait_window(dlg)
        if dlg.result is not None:
            self.svc.submit_answer(sid, dlg.result)
            self.toast("Ответ сохранён")
            self.load_tasks()

    def grade(self):
        sid = self.tt.selected()
        if not sid:
            raise ValueError("Выберите работу в таблице")
        win = tk.Toplevel(self)
        win.title("Оценка")
        win.transient(self)
        win.grab_set()
        ttk.Label(win, text="Оценка от 1 до 5:", padding=10).pack()
        var = tk.StringVar(value=str(self.subs[sid]["score"] or ""))
        ttk.Spinbox(win, from_=1, to=5, textvariable=var, width=6).pack()

        def ok():
            try:
                try:
                    score = int(var.get())
                except ValueError:
                    raise ValueError("Оценка должна быть целым числом от 1 до 5")
                self.svc.grade(sid, score)
                win.destroy()
                self.toast("Оценка сохранена")
                self.load_tasks()
            except (ValueError, PermissionError) as e:
                messagebox.showwarning("Оценка", str(e), parent=win)
        ttk.Button(win, text="Сохранить", command=ok).pack(pady=10)

    def new_task(self):
        dlg = TaskDialog(self, self.svc)
        self.wait_window(dlg)
        if dlg.created:
            self.toast("Задание создано")
            self.load_tasks()

    def build_sync(self):
        tab = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="Синхронизация API")
        ttk.Label(tab, text="Получение текущей погоды из OpenWeather с кешированием ответов "
                            "(свежий кеш → API → устаревший кеш, если нет сети).", wraplength=900).pack(anchor="w")
        row = ttk.Frame(tab)
        row.pack(fill="x", pady=8)
        self.sync_stations = self.svc.stations(only_editable=True)
        self.sync_cb = ttk.Combobox(row, state="readonly", width=34,
                                    values=[f"{s['station_code']} — {s['name']}" for s in self.sync_stations])
        if self.sync_stations:
            self.sync_cb.current(0)
        self.sync_cb.pack(side="left")
        self.force = tk.BooleanVar()
        ttk.Checkbutton(row, text="Игнорировать кеш", variable=self.force).pack(side="left", padx=10)
        ttk.Button(row, text="Синхронизировать", command=self.guard(self.sync)).pack(side="left")
        self.sync_log = tk.Text(tab, height=14, state="disabled", background="#fafafa")
        self.sync_log.pack(fill="both", expand=True)

    def sync(self):
        if self.sync_cb.current() < 0:
            raise ValueError("Выберите станцию")
        st = self.sync_stations[self.sync_cb.current()]
        msg, _ = self.svc.sync_weather(st["id"], self.force.get())
        self.sync_log.config(state="normal")
        self.sync_log.insert("end", f"[{datetime.now():%d.%m.%Y %H:%M:%S}] {st['station_code']}\n{msg}\n\n")
        self.sync_log.see("end")
        self.sync_log.config(state="disabled")
        self.toast("Синхронизация выполнена")
        self.load_measurements()
        if self.svc.role == "admin":
            self.load_cache()
            self.load_audit()

    def build_users(self):
        tab = ttk.Frame(self.nb, padding=6)
        self.nb.add(tab, text="Пользователи")
        self.ut = Table(tab, [("id", "№", 45), ("login", "Логин", 150), ("role", "Роль", 110),
                              ("school", "Школа", 200), ("active", "Активен", 80), ("created", "Создан", 130)], height=14)
        self.ut.pack(fill="both", expand=True)
        bar = ttk.Frame(tab)
        bar.pack(fill="x", pady=6)
        ttk.Button(bar, text="Добавить", command=self.guard(self.add_user)).pack(side="left", padx=2)
        ttk.Button(bar, text="Блокировать / разблокировать", command=self.guard(self.toggle_user)).pack(side="left", padx=2)
        ttk.Button(bar, text="Сбросить пароль", command=self.guard(self.reset_pw)).pack(side="left", padx=2)
        ttk.Button(bar, text="Удалить пользователя", command=self.guard(self.delete_user)).pack(side="left", padx=2)

    def load_users(self):
        self.users = {u["id"]: u for u in self.svc.list_users()}
        self.ut.fill([(u["id"], [u["id"], u["login"], self.svc.ROLE_TITLES.get(u["role"], u["role"]),
                                 u["school_name"] or "—", "да" if u["is_active"] else "нет", u["created_at"]], None)
                      for u in self.users.values()])

    def add_user(self):
        dlg = UserDialog(self, self.svc)
        self.wait_window(dlg)
        if dlg.created:
            self.toast("Пользователь создан")
            self.load_users()
            self.load_audit()

    def toggle_user(self):
        uid = self.ut.selected()
        if not uid:
            raise ValueError("Выберите пользователя")
        self.svc.set_active(uid, not self.users[uid]["is_active"])
        self.toast("Статус пользователя изменён")
        self.load_users()
        self.load_audit()

    def reset_pw(self):
        uid = self.ut.selected()
        if not uid:
            raise ValueError("Выберите пользователя")
        dlg = TextDialog(self, "Новый пароль (от 8 символов)", "", ok_text="Сбросить")
        dlg.text.config(height=2)
        self.wait_window(dlg)
        if dlg.result is not None:
            self.svc.reset_password(uid, dlg.result)
            self.toast("Пароль сброшен")
            self.load_audit()

    def delete_user(self):
        uid = self.ut.selected()
        if not uid:
            raise ValueError("Выберите пользователя")
        login = self.users[uid]["login"]
        if messagebox.askyesno("Удаление пользователя",
                               f"Удалить учётную запись «{login}»? История аудита сохранится.", parent=self):
            self.svc.delete_user(uid)
            self.toast("Учётная запись удалена")
            self.load_users()
            self.load_audit()

    def build_audit(self):
        tab = ttk.Frame(self.nb, padding=6)
        self.nb.add(tab, text="Журнал аудита")
        bar = ttk.Frame(tab)
        bar.pack(fill="x")
        self.audit_q = tk.StringVar()
        e = ttk.Entry(bar, textvariable=self.audit_q, width=30)
        e.pack(side="left")
        e.bind("<Return>", lambda ev: self.guard(self.load_audit)())
        ttk.Button(bar, text="Фильтр", command=self.guard(self.load_audit)).pack(side="left", padx=4)
        ttk.Button(bar, text="Открыть файл лога", command=self.guard(self.show_log_file)).pack(side="left", padx=4)
        ttk.Label(bar, text="(по пользователю, действию, описанию)", foreground="#666").pack(side="left")
        self.at = Table(tab, [("id", "№", 50), ("at", "Дата и время", 130), ("login", "Пользователь", 110),
                              ("action", "Действие", 100), ("entity", "Таблица", 110), ("eid", "ID записи", 70),
                              ("details", "Описание", 330), ("ip", "IP", 110)], height=16)
        self.at.pack(fill="both", expand=True, pady=6)

    def load_audit(self):
        rows = self.svc.list_audit(self.audit_q.get().strip())
        self.at.fill([(r["id"], [r["id"], r["created_at"], r["login"], r["action"], r["entity"], r["entity_id"],
                                 r["details"], r["ip_address"]], None) for r in rows])

    def show_log_file(self):
        path = os.path.join(app_directory(), "schoolmeteo.log")
        if not os.path.exists(path):
            raise ValueError("Файл журнала пока не создан: операций с ошибками ещё не было")
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            content = fh.read()[-500_000:]
        TextDialog(self, "Файл журнала приложения (последние 500 КБ)", content, readonly=True)

    def build_cache(self):
        tab = ttk.Frame(self.nb, padding=6)
        self.nb.add(tab, text="Кеш API")
        self.ct = Table(tab, [("id", "№", 45), ("key", "Ключ запроса", 200), ("src", "Источник", 130),
                              ("status", "Статус", 70), ("fetched", "Получен", 130), ("expires", "Действует до", 130),
                              ("state", "Состояние", 110)], height=14)
        self.ct.pack(fill="both", expand=True)
        bar = ttk.Frame(tab)
        bar.pack(fill="x", pady=6)
        ttk.Button(bar, text="Очистить кеш", command=self.guard(self.clear_cache)).pack(side="left")

    def load_cache(self):
        now = datetime.now()
        rows = self.svc.list_cache()
        self.ct.fill([(r["id"], [r["id"], r["request_key"], r["source_name"], r["status"], r["fetched_at"],
                                 r["expires_at"], "актуален" if r["expires_at"] > now else "устарел"], None)
                      for r in rows])

    def build_backups(self):
        tab = ttk.Frame(self.nb, padding=12)
        self.nb.add(tab, text="Резервные копии")
        settings = self.svc.cfg["backup"] if self.svc.cfg.has_section("backup") else {}
        enabled = settings.getboolean("enabled", fallback=False)
        run_time = settings.get("time", "02:00")
        folder = settings.get("directory", "backups")
        retention = settings.get("retention_days", "30")
        ttk.Label(tab, text="Резервное копирование MySQL", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(tab, text=f"Автоматически: {'включено' if enabled else 'выключено'}; ежедневно в {run_time}; "
                             f"хранение: {retention} дней; папка: {folder}", wraplength=900).pack(anchor="w", pady=8)
        ttk.Label(tab, text="Автоматическое копирование выполняется, пока приложение запущено. "
                             "Для ежедневного запуска оставляйте приложение работающим.",
                  foreground="#555", wraplength=900).pack(anchor="w", pady=4)
        bar = ttk.Frame(tab)
        bar.pack(anchor="w", pady=12)
        ttk.Button(bar, text="Создать копию сейчас", command=self.guard(self.create_backup_now)).pack(side="left", padx=(0, 8))
        ttk.Button(bar, text="Открыть папку копий", command=self.guard(self.open_backup_folder)).pack(side="left")
        self.backup_status = ttk.Label(tab, text="")
        self.backup_status.pack(anchor="w", pady=8)

    def create_backup_now(self):
        path = backup.create_backup(self.svc.cfg, app_directory())
        self.backup_status.config(text=f"Копия создана: {path}")
        self.toast("Резервная копия успешно создана")

    def open_backup_folder(self):
        import subprocess
        settings = self.svc.cfg["backup"] if self.svc.cfg.has_section("backup") else {}
        folder = settings.get("directory", "backups")
        if not os.path.isabs(folder):
            folder = os.path.join(app_directory(), folder)
        os.makedirs(folder, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(folder)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])

    def clear_cache(self):
        if messagebox.askyesno("Очистка кеша", "Удалить все записи кеша API?", parent=self):
            self.svc.clear_cache()
            self.toast("Кеш очищен")
            self.load_cache()
            self.load_audit()


def run(svc):
    while True:
        login = LoginWindow(svc)
        login.mainloop()
        if not login.success:
            break
        win = MainWindow(svc)
        win.mainloop()
        if not win.logged_out:
            break
        svc.user = None


def main():
    here = app_directory()
    log_path = os.path.join(here, "schoolmeteo.log")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=5, encoding="utf-8"),
                  logging.StreamHandler(sys.stderr)],
    )
    logging.info("Запуск приложения SchoolMeteo")
    cfg = core.load_config(os.path.join(here, "config.ini"))
    try:
        db = core.DB(cfg)
    except ImportError:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Не установлен драйвер", "Выполните в командной строке:\n\npip install mysql-connector-python")
        sys.exit(1)
    except Exception as e:
        logging.exception("Не удалось подключиться к MySQL")
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Нет подключения к БД",
                             f"{e}\n\nПроверьте, что MySQL запущен, и параметры в config.ini (host, port, user, password, database).")
        sys.exit(1)
    try:  
        for q in ("SELECT 1 FROM user_account LIMIT 1", "SELECT 1 FROM audit_log LIMIT 1",
                  "SELECT 1 FROM api_cache LIMIT 1", "SELECT 1 FROM measurement LIMIT 1"):
            db.query(q)
    except Exception as e:
        logging.exception("Проверка структуры БД не пройдена")
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("База не подготовлена",
                             "Не найдены новые таблицы или поля. Выполните schema_extra.sql в phpMyAdmin "
                             "(база school_weather → вкладка SQL).\n\n" + str(e))
        sys.exit(1)
    scheduler = backup.BackupScheduler(cfg, here, logging.getLogger("backup"))
    scheduler.start()
    try:
        run(core.Service(db, cfg))
    except Exception:
        logging.exception("Критическая ошибка приложения")
        raise
    finally:
        scheduler.stop()
        try:
            db.conn.close()
        except Exception:
            logging.exception("Ошибка закрытия соединения с БД")


if __name__ == "__main__":
    main()
