# -*- coding: utf-8 -*-
"""Pearl Rigs — мобильный мониторинг ригов Pearl (PRL) на пуле Kryptex.

Kivy-приложение (Android / Windows): показывает, сколько ригов (воркеров)
в сети, их хешрейт, последние шары и баланс кошелька на пуле Kryptex.

Данные: публичный API пула Kryptex Pool
  - воркеры:  /prl/api/v3/miner/workers/{wallet}
  - баланс:   /prl/api/v1/miner/balance/{wallet}

Запуск на ПК (для отладки):   python main.py
Сборка APK для Android:       buildozer android debug   (см. README.md)
"""
from __future__ import annotations

import json
import os
import ssl
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform

APP_NAME = "Pearl Rigs"
APP_VERSION = "1.0.0"
REFRESH_SEC = 30

POOL = "https://pool.kryptex.com"
API_WORKERS = POOL + "/prl/api/v3/miner/workers/{wallet}"
API_BALANCE = POOL + "/prl/api/v1/miner/balance/{wallet}"

# палитра как в Pearl Miner GUI
BG = "#16171c"
CARD = "#20222a"
CARD2 = "#2c2f3a"
TEXT = "#e9ebf2"
MUTED = "#8d93a6"
ACCENT = "#f2a33c"
GREEN = "#3ecf8e"
RED = "#e5534b"


def rgba(hex_color: str, alpha: float = 1.0):
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0,
            int(h[4:6], 16) / 255.0, float(alpha))


def _make_ssl_context():
    try:
        import certifi  # на Android без него не проверить HTTPS-сертификат
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


_SSL_CTX = _make_ssl_context()


def http_json(url: str, timeout: float = 12.0):
    req = urllib.request.Request(url, headers={
        "User-Agent": f"PearlRigsMonitor/{APP_VERSION}",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _f(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def fmt_hash(v) -> str:
    h = _f(v)
    if h <= 0:
        return "0 H/s"
    for unit, div in (("TH/s", 1e12), ("GH/s", 1e9), ("MH/s", 1e6), ("kH/s", 1e3)):
        if h >= div:
            x = h / div
            return f"{x:.2f} {unit}" if x < 100 else f"{x:.1f} {unit}"
    return f"{h:.0f} H/s"


def fmt_prl(v) -> str:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "—"
    s = f"{x:.4f}".rstrip("0").rstrip(".")
    return s if s else "0"


def fmt_ago(ms) -> str:
    try:
        ts = float(ms) / 1000.0
    except (TypeError, ValueError):
        return "—"
    if ts <= 0:
        return "—"
    d = max(0.0, time.time() - ts)
    if d < 3:
        return "только что"
    if d < 60:
        return f"{int(d)} с назад"
    if d < 3600:
        return f"{int(d // 60)} мин назад"
    if d < 86400:
        return f"{int(d // 3600)} ч назад"
    return f"{int(d // 86400)} дн назад"


def short_wallet(w: str) -> str:
    w = (w or "").strip()
    if len(w) <= 22:
        return w
    return f"{w[:10]}…{w[-6:]}"


# --------------------------------------------------------------------------- виджеты
class Card(BoxLayout):
    """Тёмная карточка со скруглёнными углами."""

    def __init__(self, bg=CARD, radius=None, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        super().__init__(**kwargs)
        radius = dp(14) if radius is None else radius
        with self.canvas.before:
            self._col = Color(*rgba(bg))
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[radius])
        self.bind(pos=self._sync_bg, size=self._sync_bg)
        self._sync_bg()

    def _sync_bg(self, *args):
        self._rect.pos = self.pos
        self._rect.size = self.size


class FlatButton(Button):
    """Плоская кнопка со скруглёнными углами (без стандартной текстуры Kivy)."""

    def __init__(self, bg=CARD2, fg=TEXT, radius=None, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        super().__init__(**kwargs)
        radius = dp(10) if radius is None else radius
        self._rgb = rgba(bg)
        self._rgb_down = rgba(bg, 0.72)
        with self.canvas.before:
            self._col = Color(*self._rgb)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[radius])
        self.color = rgba(fg)
        self.disabled_color = rgba(MUTED)
        self.bind(pos=self._sync_btn, size=self._sync_btn, state=self._sync_btn, disabled=self._sync_btn)

    def _sync_btn(self, *args):
        self._rect.pos = self.pos
        self._rect.size = self.size
        if self.disabled:
            self._col.rgba = (self._rgb[0], self._rgb[1], self._rgb[2], self._rgb[3] * 0.35)
        elif self.state == "down":
            self._col.rgba = self._rgb_down
        else:
            self._col.rgba = self._rgb


class Pill(Label):
    """Маленький цветной бейдж-статус (В СЕТИ / ОФФЛАЙН)."""

    def __init__(self, text="", bg=GREEN, fg=BG, **kwargs):
        kwargs.setdefault("font_size", sp(10))
        kwargs.setdefault("bold", True)
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(88), dp(24)))
        super().__init__(text=text, color=rgba(fg), **kwargs)
        with self.canvas.before:
            self._col = Color(*rgba(bg))
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
        self.bind(pos=self._sync_pill, size=self._sync_pill)

    def _sync_pill(self, *args):
        self._rect.pos = self.pos
        self._rect.size = self.size


class Bar(Widget):
    """Полоса прогресса до выплаты."""

    def __init__(self, pct=0.0, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(10))
        super().__init__(**kwargs)
        self._pct = max(0.0, min(100.0, _f(pct)))
        with self.canvas:
            self._bg_col = Color(*rgba(CARD2))
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(5)])
            self._fg_col = Color(*rgba(ACCENT))
            self._fg = RoundedRectangle(pos=self.pos, size=(0, self.height), radius=[dp(5)])
        self.bind(pos=self._sync_bar, size=self._sync_bar)
        self._sync_bar()

    def set_pct(self, pct):
        self._pct = max(0.0, min(100.0, _f(pct)))
        self._sync_bar()

    def _sync_bar(self, *args):
        self._bg.pos = self.pos
        self._bg.size = self.size
        w = self.width * self._pct / 100.0
        self._fg.pos = self.pos
        self._fg.size = (max(w, 0.0), self.height)
        self._fg_col.rgba = rgba(GREEN if self._pct >= 100 else ACCENT)


def mk_label(text="", size=12, color=TEXT, bold=False, halign="left",
             shorten=False, markup=False, max_lines=1):
    lbl = Label(text=text, font_size=sp(size), color=rgba(color), bold=bold,
                halign=halign, valign="middle", shorten=shorten, markup=markup,
                max_lines=max_lines)
    lbl.bind(width=lambda l, w: setattr(l, "text_size", (w, None)))
    return lbl


# --------------------------------------------------------------------------- приложение
class PearlRigsApp(App):
    title = APP_NAME

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.wallet = ""
        self._busy = False

    # ---------- конфиг (кошелёк) ----------
    def _config_file(self) -> Path:
        override = os.environ.get("PEARL_RIGS_CONFIG")
        if override:
            return Path(override)
        return Path(self.user_data_dir) / "config.json"

    def _load_wallet(self) -> str:
        env = (os.environ.get("PEARL_RIGS_WALLET") or "").strip()
        if env:
            return env
        try:
            with open(self._config_file(), "r", encoding="utf-8") as f:
                return str(json.load(f).get("wallet") or "").strip()
        except Exception:
            return ""

    def _save_wallet(self, wallet: str) -> bool:
        try:
            p = self._config_file()
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"wallet": wallet}, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    # ---------- интерфейс ----------
    def build(self):
        if platform not in ("android", "ios"):
            Window.size = (430, 900)
        Window.clearcolor = rgba(BG)
        Window.softinput_mode = "below_target"

        root = BoxLayout(orientation="vertical", padding=[dp(14), dp(10), dp(14), dp(8)], spacing=dp(8))

        # шапка
        head = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        logo_path = str(Path(__file__).resolve().parent / "assets" / "logo.png")
        head.add_widget(Image(source=logo_path, size_hint=(None, None), size=(dp(46), dp(46))))
        tbox = BoxLayout(orientation="vertical")
        tbox.add_widget(mk_label("PEARL RIGS", 20, TEXT, bold=True))
        tbox.add_widget(mk_label("мониторинг ригов · Kryptex PRL", 10, MUTED))
        head.add_widget(tbox)
        self.refresh_btn = FlatButton(text="Обновить", font_size=sp(11), bold=True, bg=ACCENT, fg=BG,
                                      size_hint=(None, None), size=(dp(94), dp(36)))
        self.refresh_btn.bind(on_release=lambda *_: self.refresh())
        head.add_widget(self.refresh_btn)
        root.add_widget(head)

        # строка кошелька (тап → настройки)
        self.wallet_btn = FlatButton(text="кошелёк не указан · нажмите, чтобы задать", font_size=sp(10),
                                     bg=CARD, fg=MUTED, size_hint_y=None, height=dp(32))
        self.wallet_btn.bind(on_release=lambda *_: self.open_settings())
        root.add_widget(self.wallet_btn)

        # прокручиваемая область
        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False, bar_width=dp(3),
                            bar_color=rgba(ACCENT, 0.55), bar_inactive_color=rgba(CARD2))
        content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10),
                            padding=[0, dp(2), 0, dp(2)])
        content.bind(minimum_height=content.setter("height"))

        # карточка «ригов онлайн»
        summary = Card(height=dp(136), size_hint_y=None, spacing=dp(2),
                       padding=[dp(14), dp(10), dp(14), dp(10)])
        summary.add_widget(mk_label("РИГОВ ОНЛАЙН", 10, MUTED, bold=True))
        row_big = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        self.online_lbl = mk_label("— / —", 38, MUTED, bold=True)
        self.online_lbl.size_hint_x = None
        self.online_lbl.width = dp(148)
        row_big.add_widget(self.online_lbl)
        row_big.add_widget(mk_label("в сети / всего", 11, MUTED))
        summary.add_widget(row_big)
        self.sum_hash_lbl = mk_label("суммарный хешрейт: —", 12, TEXT)
        summary.add_widget(self.sum_hash_lbl)
        self.updated_lbl = mk_label("обновление каждые 30 с", 10, MUTED)
        summary.add_widget(self.updated_lbl)
        content.add_widget(summary)

        # карточки воркеров
        self.workers_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10))
        self.workers_box.bind(minimum_height=self.workers_box.setter("height"))
        content.add_widget(self.workers_box)

        # карточка баланса
        bal = Card(height=dp(140), size_hint_y=None, spacing=dp(4),
                   padding=[dp(14), dp(10), dp(14), dp(10)])
        bal.add_widget(mk_label("БАЛАНС ПУЛА", 10, MUTED, bold=True))
        self.bal_total_lbl = mk_label("— PRL", 26, ACCENT, bold=True)
        bal.add_widget(self.bal_total_lbl)
        self.bal_sub_lbl = mk_label("подтверждено: — · в созревании: —", 11, MUTED)
        bal.add_widget(self.bal_sub_lbl)
        self.bal_bar = Bar(0.0)
        bal.add_widget(self.bal_bar)
        self.bal_note_lbl = mk_label("до выплаты: — · порог — PRL", 10, MUTED)
        bal.add_widget(self.bal_note_lbl)
        content.add_widget(bal)

        foot = mk_label(f"{APP_NAME} v{APP_VERSION} · данные Kryptex Pool API", 9, MUTED, halign="center")
        foot.size_hint_y = None
        foot.height = dp(18)
        content.add_widget(foot)

        scroll.add_widget(content)
        root.add_widget(scroll)
        return root

    def on_start(self):
        self.wallet = self._load_wallet()
        self._update_wallet_btn()
        self._render_idle()
        Clock.schedule_interval(self._auto_tick, REFRESH_SEC)
        if self.wallet:
            self.refresh()
        else:
            self.open_settings()

    def on_pause(self):
        return True

    def on_resume(self):
        if self.wallet and not self._busy:
            self.refresh()

    # ---------- настройки ----------
    def _update_wallet_btn(self):
        if self.wallet:
            self.wallet_btn.text = f"кошелёк: {short_wallet(self.wallet)}  ·  изменить"
            self.wallet_btn.color = rgba(TEXT)
        else:
            self.wallet_btn.text = "кошелёк не указан · нажмите, чтобы задать"
            self.wallet_btn.color = rgba(MUTED)

    def open_settings(self):
        box = Card(bg=CARD, padding=[dp(14), dp(12), dp(14), dp(12)], spacing=dp(10))
        box.add_widget(mk_label("Кошелёк Pearl (PRL) с пула Kryptex", 12, MUTED))
        ti = TextInput(text=self.wallet, multiline=False, font_size=sp(13),
                       size_hint_y=None, height=dp(42),
                       background_color=rgba(CARD2), foreground_color=rgba(TEXT),
                       cursor_color=rgba(ACCENT), hint_text="prl1…",
                       padding=[dp(10), dp(10), dp(10), dp(10)])
        box.add_widget(ti)
        row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(10))
        btn_cancel = FlatButton(text="Отмена", font_size=sp(13), bg=CARD2, fg=TEXT)
        btn_save = FlatButton(text="Сохранить", font_size=sp(13), bold=True, bg=ACCENT, fg=BG)
        row.add_widget(btn_cancel)
        row.add_widget(btn_save)
        box.add_widget(row)

        popup = Popup(title="Настройки", title_size=sp(14), title_color=rgba(TEXT),
                      separator_color=rgba(ACCENT), content=box,
                      size_hint=(0.92, None), height=dp(238),
                      background="", background_color=(0, 0, 0, 0))

        def _save(*_):
            w = ti.text.strip()
            self.wallet = w
            self._save_wallet(w)
            self._update_wallet_btn()
            popup.dismiss()
            if w:
                self.refresh()
            else:
                self._render_idle()

        def _cancel(*_):
            popup.dismiss()

        btn_save.bind(on_release=_save)
        btn_cancel.bind(on_release=_cancel)
        popup.open()

    # ---------- загрузка данных ----------
    def _auto_tick(self, _dt):
        if self.wallet and not self._busy:
            self.refresh()

    def refresh(self):
        if self._busy:
            return
        wallet = self.wallet.strip()
        if not wallet:
            self.open_settings()
            return
        self._busy = True
        self.refresh_btn.disabled = True
        self.refresh_btn.text = "Загрузка…"
        threading.Thread(target=self._fetch, args=(wallet,), daemon=True).start()

    def _fetch(self, wallet: str):
        w = urllib.parse.quote(wallet, safe="")
        workers = None
        balance = None
        err = None
        try:
            wj = http_json(API_WORKERS.format(wallet=w))
            workers = list(wj.get("results") or []) if isinstance(wj, dict) else []
        except Exception as e:
            err = f"воркеры: {e}"
        try:
            bj = http_json(API_BALANCE.format(wallet=w))
            balance = bj if isinstance(bj, dict) else None
        except Exception as e:
            if err is None:
                err = f"баланс: {e}"
        Clock.schedule_once(lambda _dt: self._on_fetched(wallet, workers, balance, err), 0)

    def _on_fetched(self, wallet, workers, balance, err):
        self._busy = False
        self.refresh_btn.disabled = False
        self.refresh_btn.text = "Обновить"
        if wallet != self.wallet.strip():
            return
        if workers is None and balance is None:
            self._render_error(err or "нет связи с пулом")
            return
        self._render(workers, balance, err)

    # ---------- отрисовка ----------
    def _render_idle(self):
        self.online_lbl.text = "— / —"
        self.online_lbl.color = rgba(MUTED)
        self.sum_hash_lbl.text = "суммарный хешрейт: —"
        self.updated_lbl.text = "укажите кошелёк, чтобы начать мониторинг"
        self.workers_box.clear_widgets()
        self._render_balance({})

    def _render_error(self, err):
        self.online_lbl.text = "— / —"
        self.online_lbl.color = rgba(MUTED)
        self.sum_hash_lbl.text = "суммарный хешрейт: —"
        self.updated_lbl.text = "нет связи с пулом — попробую ещё раз через 30 с"
        self.workers_box.clear_widgets()
        self.workers_box.add_widget(self._msg_card("Ошибка запроса к Kryptex:\n" + str(err), RED))

    def _render(self, workers, balance, err=None):
        now = datetime.now().strftime("%H:%M:%S")
        if workers is None:
            self.online_lbl.text = "— / —"
            self.online_lbl.color = rgba(MUTED)
            self.sum_hash_lbl.text = "суммарный хешрейт: —"
            self.workers_box.clear_widgets()
            self.workers_box.add_widget(self._msg_card("Не удалось получить список воркеров:\n" + str(err), RED))
        else:
            online = [w for w in workers if str(w.get("status", "")).lower() == "online"]
            total = len(workers)
            self.online_lbl.text = f"{len(online)} / {total}"
            if online:
                self.online_lbl.color = rgba(GREEN)
            elif total:
                self.online_lbl.color = rgba(RED)
            else:
                self.online_lbl.color = rgba(MUTED)
            sum_h = sum(_f(w.get("avg_hashrate_30m")) for w in online)
            self.sum_hash_lbl.text = f"суммарный хешрейт (30 мин): {fmt_hash(sum_h) if online else '0 H/s'}"
            self.workers_box.clear_widgets()
            if not workers:
                self.workers_box.add_widget(self._msg_card(
                    "Воркеров пока нет.\nЗапустите майнер с этим кошельком — риг появится здесь."))
            else:
                workers_sorted = sorted(
                    workers,
                    key=lambda w: (0 if str(w.get("status", "")).lower() == "online" else 1,
                                   -_f(w.get("avg_hashrate_30m"))),
                )
                for w in workers_sorted:
                    self.workers_box.add_widget(self._worker_card(w))
        self.updated_lbl.text = f"обновлено {now} · авто каждые {REFRESH_SEC} с"
        self._render_balance(balance or {})

    def _render_balance(self, bal):
        if not isinstance(bal, dict) or not bal:
            self.bal_total_lbl.text = "— PRL"
            self.bal_sub_lbl.text = "подтверждено: — · в созревании: —"
            self.bal_note_lbl.text = "баланс недоступен"
            self.bal_bar.set_pct(0.0)
            return
        total = _f(bal.get("total"))
        conf = _f(bal.get("confirmed"))
        unc = _f(bal.get("unconfirmed"))
        thr = _f(bal.get("threshold"))
        pct = _f(bal.get("reached_pct"))
        self.bal_total_lbl.text = f"{fmt_prl(total)} PRL"
        self.bal_sub_lbl.text = f"подтверждено: {fmt_prl(conf)} · в созревании: {fmt_prl(unc)}"
        self.bal_note_lbl.text = f"до выплаты: {pct:.0f}% · порог {thr:g} PRL"
        self.bal_bar.set_pct(pct)

    def _msg_card(self, text, color=MUTED):
        card = Card(height=dp(80), size_hint_y=None, padding=[dp(12), dp(12), dp(12), dp(12)])
        lbl = mk_label(text, 12, color, halign="center", max_lines=4)
        card.add_widget(lbl)
        return card

    def _worker_card(self, w):
        online = str(w.get("status", "")).lower() == "online"
        card = Card(height=dp(150), size_hint_y=None, spacing=dp(3),
                    padding=[dp(12), dp(10), dp(12), dp(10)])

        row = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(8))
        row.add_widget(mk_label(str(w.get("worker") or "—"), 16, TEXT, bold=True, shorten=True))
        row.add_widget(Pill("В СЕТИ" if online else "ОФФЛАЙН",
                            bg=GREEN if online else CARD2, fg=BG if online else MUTED))
        card.add_widget(row)

        h30 = fmt_hash(w.get("avg_hashrate_30m")) if online else "—"
        h3 = fmt_hash(w.get("avg_hashrate_3h"))
        h24 = fmt_hash(w.get("avg_hashrate_24h"))
        row_h = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(8))
        row_h.add_widget(mk_label(h30, 24, ACCENT if online else MUTED, bold=True))
        cap = mk_label("за 30 мин", 10, MUTED, halign="right")
        cap.size_hint_x = None
        cap.width = dp(70)
        row_h.add_widget(cap)
        card.add_widget(row_h)

        card.add_widget(mk_label(f"3 ч: {h3}  ·  24 ч: {h24}", 11, MUTED))
        card.add_widget(mk_label(
            f"шары: принято {w.get('valid', 0)} · старых {w.get('stale', 0)} · битых {w.get('invalid', 0)}",
            10, MUTED))
        agent = str(w.get("agent") or "—")
        country = str(w.get("country") or "—")
        card.add_widget(mk_label(f"{agent} · {country} · шар: {fmt_ago(w.get('last_share'))}", 10, MUTED))
        return card


if __name__ == "__main__":
    PearlRigsApp().run()
