# language: Python 3.10+, file: main.py, target: Android (Kivy + buildozer)

import threading, time
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.spinner import Spinner
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.clock import Clock
from requests import Session
from requests.exceptions import RequestException

REPORT_URL = "https://discord.com/api/v10/report"
ME_URL     = "https://discord.com/api/v10/users/@me"
REASONS = [
    ("Illegal Content",  "illegal"),
    ("Harassment",       "harassment"),
    ("Spam or Phishing", "spam"),
    ("Self Harm",        "self_harm"),
    ("NSFW Content",     "nsfw"),
]
UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"

class Reporter:
    def __init__(s, token, guild, channel, message, reason, workers=4):
        s.session = Session()
        s.session.headers.update({"User-Agent": UA, "Authorization": token, "Content-Type": "application/json"})
        s.payload = {"channel_id": channel, "guild_id": guild, "message_id": message, "reason": reason}
        s.workers, s.sent, s.errors, s.running = workers, 0, 0, False
        s._lock, s._stop, s._log = threading.Lock(), threading.Event(), None

    def _bump(s, k):
        with s._lock: setattr(s, k, getattr(s, k) + 1)

    def _push(s, tag, msg):
        if s._log: Clock.schedule_once(lambda dt: s._log(tag, msg), 0)

    def _worker(s):
        while not s._stop.is_set():
            try: r = s.session.post(REPORT_URL, json=s.payload, timeout=15)
            except RequestException as e:
                s._bump("errors"); s._push("err", e.__class__.__name__); time.sleep(1); continue
            if r.status_code in (200, 201, 204):
                s._bump("sent"); s._push("ok", f"sent #{s.sent}")
            elif r.status_code == 401:
                s._push("fatal", "token invalid"); s._stop.set(); return
            elif r.status_code == 429:
                try: retry = float(r.json().get("retry_after", 1))
                except Exception: retry = 1
                s._push("warn", f"rate limited {retry:.1f}s"); time.sleep(retry)
            else:
                s._bump("errors"); s._push("err", f"http {r.status_code}"); time.sleep(0.5)

    def start(s, log_fn):
        s._log = log_fn; s.running = True; s._stop.clear()
        for _ in range(s.workers):
            threading.Thread(target=s._worker, daemon=True).start()

    def stop(s):
        s._stop.set(); s.running = False

class BotUI(BoxLayout):
    def __init__(s, **kw):
        super().__init__(orientation="vertical", padding=12, spacing=8, **kw)
        s.reporter = None
        s.add_widget(Label(text="[b]DISCORD REPORT TOOL[/b]", markup=True, size_hint=(1, 0.07), color=(1, 0.3, 0.3, 1)))
        s.token_in   = s._field("Token", password=True)
        s.guild_in   = s._field("Server ID")
        s.channel_in = s._field("Channel ID")
        s.message_in = s._field("Message ID")
        row = BoxLayout(size_hint=(1, 0.09), spacing=8)
        row.add_widget(Label(text="Reason", size_hint=(0.3, 1)))
        s.reason_spin = Spinner(text=REASONS[0][0], values=[r[0] for r in REASONS], size_hint=(0.7, 1))
        row.add_widget(s.reason_spin); s.add_widget(row)
        row2 = BoxLayout(size_hint=(1, 0.09), spacing=8)
        row2.add_widget(Label(text="Workers", size_hint=(0.3, 1)))
        s.workers_in = TextInput(text="4", input_filter="int", multiline=False, size_hint=(0.7, 1))
        row2.add_widget(s.workers_in); s.add_widget(row2)
        br = BoxLayout(size_hint=(1, 0.1), spacing=8)
        s.start_btn = Button(text="Start"); s.start_btn.bind(on_press=s.on_start)
        s.stop_btn  = Button(text="Stop", disabled=True); s.stop_btn.bind(on_press=s.on_stop)
        br.add_widget(s.start_btn); br.add_widget(s.stop_btn); s.add_widget(br)
        s.status = Label(text="idle", size_hint=(1, 0.06), color=(0.8, 0.8, 0.8, 1))
        s.add_widget(s.status)
        sc = ScrollView(size_hint=(1, 0.4))
        s.log_label = Label(text="", halign="left", valign="top", size_hint_y=None, markup=True)
        s.log_label.bind(texture_size=lambda i, v: setattr(i, "height", v[1]))
        s.log_label.bind(width=lambda i, v: setattr(i, "text_size", (v, None)))
        sc.add_widget(s.log_label); s.add_widget(sc)
        Clock.schedule_interval(s._tick, 0.5)

    def _field(s, placeholder, password=False):
        row = BoxLayout(size_hint=(1, 0.1), spacing=8)
        row.add_widget(Label(text=placeholder, size_hint=(0.3, 1)))
        ti = TextInput(hint_text=placeholder, multiline=False, password=password, size_hint=(0.7, 1))
        row.add_widget(ti); s.add_widget(row); return ti

    def _log(s, tag, msg):
        color = {"ok": "4caf50", "err": "ff5252", "warn": "ffc107", "fatal": "ff1744"}.get(tag, "c8c8c8")
        prefix = {"ok": "[+]", "err": "[!]", "warn": "[~]", "fatal": "[x]"}.get(tag, ">")
        s.log_label.text += f"[color={color}]{prefix} {msg}[/color]\n"

    def _tick(s, dt):
        if s.reporter and s.reporter.running:
            s.status.text = f"running — sent: {s.reporter.sent}  errors: {s.reporter.errors}"

    def on_start(s, *a):
        token, guild, channel, message = (s.token_in.text.strip(), s.guild_in.text.strip(),
                                          s.channel_in.text.strip(), s.message_in.text.strip())
        reason = dict(REASONS)[s.reason_spin.text]
        workers = int(s.workers_in.text or "4")
        if not all([token, guild, channel, message]):
            s._log("err", "fill all fields"); return
        s.status.text = "validating token…"
        threading.Thread(target=s._validate_and_start,
                         args=(token, guild, channel, message, reason, workers), daemon=True).start()

    def _validate_and_start(s, token, guild, channel, message, reason, workers):
        try:
            ss = Session(); ss.headers.update({"Authorization": token, "User-Agent": UA})
            r = ss.get(ME_URL, timeout=10)
            if r.status_code != 200:
                Clock.schedule_once(lambda dt: s._log("err", f"invalid token ({r.status_code})")); return
        except RequestException as e:
            Clock.schedule_once(lambda dt: s._log("err", e.__class__.__name__)); return
        s.reporter = Reporter(token, guild, channel, message, reason, workers)
        s.reporter.start(s._log)
        Clock.schedule_once(lambda dt: s._log("ok", f"started, {workers} workers"))
        Clock.schedule_once(lambda dt: setattr(s.start_btn, "disabled", True))
        Clock.schedule_once(lambda dt: setattr(s.stop_btn, "disabled", False))

    def on_stop(s, *a):
        if s.reporter and s.reporter.running: s.reporter.stop(); s._log("warn", "stopped")
        s.start_btn.disabled = False; s.stop_btn.disabled = True; s.status.text = "idle"

class ReportBotApp(App):
    def build(s):
        from kivy.core.window import Window
        Window.clearcolor = (0.08, 0.08, 0.08, 1)
        return BotUI()

if __name__ == "__main__":
    ReportBotApp().run()
