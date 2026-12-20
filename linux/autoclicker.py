#!/usr/bin/env python3
"""Einfacher Autoclicker fuer Linux (X11 und Wayland).

Sendet Tasten ueber /dev/uinput und liest die Start/Stop-Taste aus /dev/input.
Einmalige Einrichtung:  bash einrichten.sh
Selbsttest:             python3 autoclicker.py --test
"""
import ctypes
import ctypes.util
import fcntl
import glob
import os
import queue
import random
import select
import struct
import sys
import threading
import time

EV_SYN, EV_KEY, EV_REL = 0, 1, 2
EVENT_FORMAT = "llHHi"  # struct input_event
EVENT_SIZE = struct.calcsize(EVENT_FORMAT)

UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_SET_RELBIT = 0x40045566
UI_DEV_SETUP = 0x405C5503
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
EVIOCGNAME_256 = 0x81004506

DEVICE_PREFIX = "Autoclicker virtuell"
KEY_F6, KEY_F24 = 64, 194
BUTTON_START_DELAY = 3.0

MOUSE = [
    (0x110, "Maus: Linksklick"),
    (0x111, "Maus: Rechtsklick"),
    (0x112, "Maus: Mittelklick"),
    (0x113, "Maus: Seitentaste 1"),
    (0x114, "Maus: Seitentaste 2"),
]

# Kernel-Tastencodes; Zeichentasten werden spaeter nach Tastaturlayout beschriftet.
CHAR_KEYS = {}
for _first, _chars in ((2, "1234567890-="), (16, "QWERTYUIOP[]"),
                       (30, "ASDFGHJKL;'`"), (43, "\\ZXCVBNM,./")):
    for _i, _c in enumerate(_chars):
        CHAR_KEYS[_first + _i] = _c
CHAR_KEYS[86] = "<"

NAMED_KEYS = {
    1: "Esc", 14: "Rücktaste", 15: "Tab", 28: "Enter", 57: "Leertaste",
    29: "Strg links", 97: "Strg rechts", 42: "Umschalt links",
    54: "Umschalt rechts", 56: "Alt links", 100: "Alt Gr",
    125: "Super links", 126: "Super rechts", 127: "Menü",
    58: "Feststelltaste", 69: "Num Lock", 70: "Rollen", 99: "Druck",
    119: "Pause", 110: "Einfg", 111: "Entf", 102: "Pos1", 107: "Ende",
    104: "Bild auf", 109: "Bild ab", 103: "Pfeil hoch", 108: "Pfeil runter",
    105: "Pfeil links", 106: "Pfeil rechts",
    82: "Num 0", 79: "Num 1", 80: "Num 2", 81: "Num 3", 75: "Num 4",
    76: "Num 5", 77: "Num 6", 71: "Num 7", 72: "Num 8", 73: "Num 9",
    83: "Num Komma", 96: "Num Enter", 78: "Num +", 74: "Num -",
    55: "Num *", 98: "Num /", 117: "Num =",
    113: "Ton aus", 114: "Leiser", 115: "Lauter", 163: "Nächster Titel",
    164: "Wiedergabe/Pause", 165: "Voriger Titel", 166: "Medien-Stopp",
    158: "Browser zurück", 159: "Browser vor",
}
FUNCTION_KEYS = {59 + i: "F%d" % (i + 1) for i in range(10)}
FUNCTION_KEYS.update({87: "F11", 88: "F12"})
FUNCTION_KEYS.update({183 + i: "F%d" % (i + 13) for i in range(12)})

KEYBOARD_CODES = sorted(set(CHAR_KEYS) | set(NAMED_KEYS) | set(FUNCTION_KEYS))
MOUSE_CODES = [code for code, _ in MOUSE]


def layout_labels():
    """Beschriftung der Zeichentasten nach aktivem Layout (z. B. Y/Z bei QWERTZ)."""
    labels = dict(CHAR_KEYS)
    dead = {0xFE50: "`", 0xFE51: "´", 0xFE52: "^", 0xFE53: "~"}
    try:
        x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        x11.XkbKeycodeToKeysym.argtypes = [
            ctypes.c_void_p, ctypes.c_ubyte, ctypes.c_int, ctypes.c_int]
        x11.XkbKeycodeToKeysym.restype = ctypes.c_ulong
        display = x11.XOpenDisplay(None)
        if not display:
            return labels
        for code in CHAR_KEYS:
            sym = x11.XkbKeycodeToKeysym(display, code + 8, 0, 0)
            if 0x21 <= sym <= 0x7E or 0xA1 <= sym <= 0xFF:
                char = chr(sym)
                labels[code] = char.upper() if len(char.upper()) == 1 else char
            elif sym in dead:
                labels[code] = dead[sym]
        x11.XCloseDisplay(display)
    except (OSError, AttributeError):
        pass
    return labels


def build_key_list():
    chars = sorted(layout_labels().items(),
                   key=lambda kv: (not kv[1].isalpha(), not kv[1].isdigit(), kv[1]))
    items = list(MOUSE)
    items += [(code, "Taste: " + name) for code, name in chars]
    items += [(code, "Taste: " + name) for code, name in FUNCTION_KEYS.items()]
    items += [(code, "Taste: " + name) for code, name in NAMED_KEYS.items()]
    return items


class VirtualDevice:
    """Virtuelle Tastatur oder Maus ueber uinput."""

    def __init__(self, name, codes, is_mouse):
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        try:
            fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
            for code in codes:
                fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
            if is_mouse:  # ohne Bewegungsachsen wird das Geraet nicht als Maus erkannt
                fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_REL)
                fcntl.ioctl(self.fd, UI_SET_RELBIT, 0)
                fcntl.ioctl(self.fd, UI_SET_RELBIT, 1)
            setup = struct.pack("HHHH80sI", 0x03, 0x1234, 0x5679 if is_mouse else 0x5678,
                                1, name.encode(), 0)
            fcntl.ioctl(self.fd, UI_DEV_SETUP, setup)
            fcntl.ioctl(self.fd, UI_DEV_CREATE)
        except OSError:
            os.close(self.fd)
            raise

    def send(self, code, value):
        os.write(self.fd, struct.pack(EVENT_FORMAT, 0, 0, EV_KEY, code, value)
                 + struct.pack(EVENT_FORMAT, 0, 0, EV_SYN, 0, 0))

    def close(self):
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        finally:
            os.close(self.fd)


class Output:
    def __init__(self):
        self.keyboard = VirtualDevice(DEVICE_PREFIX + " Tastatur", KEYBOARD_CODES, False)
        try:
            self.mouse = VirtualDevice(DEVICE_PREFIX + " Maus", MOUSE_CODES, True)
        except OSError:
            self.keyboard.close()
            raise

    def send(self, code, value):
        (self.mouse if code in MOUSE_CODES else self.keyboard).send(code, value)

    def close(self):
        self.keyboard.close()
        self.mouse.close()


class HotkeyListener(threading.Thread):
    """Meldet nur die gewaehlte Start/Stop-Taste; andere Tasten werden verworfen."""

    def __init__(self):
        super().__init__(daemon=True)
        self.hotkey = KEY_F6
        self.presses = queue.Queue()
        self.denied = False
        self.devices = {}  # fd -> Pfad
        self.ignored = set()

    def rescan(self):
        paths = set(glob.glob("/dev/input/event*"))
        self.ignored &= paths
        known = set(self.devices.values()) | self.ignored
        denied = False
        for path in paths - known:
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except PermissionError:
                denied = True
                continue
            except OSError:
                continue
            try:
                raw = fcntl.ioctl(fd, EVIOCGNAME_256, bytes(256))
                name = raw.split(b"\0")[0].decode(errors="replace")
            except OSError:
                name = ""
            if name.startswith(DEVICE_PREFIX):  # eigene Klicks nicht als Hotkey werten
                os.close(fd)
                self.ignored.add(path)
            else:
                self.devices[fd] = path
        self.denied = denied

    def run(self):
        next_scan = 0.0
        while True:
            if time.monotonic() >= next_scan:
                self.rescan()
                next_scan = time.monotonic() + 2
            if not self.devices:
                time.sleep(0.5)
                continue
            readable, _, _ = select.select(list(self.devices), [], [], 0.5)
            for fd in readable:
                try:
                    data = os.read(fd, EVENT_SIZE * 64)
                except BlockingIOError:
                    continue
                except OSError:  # Geraet abgezogen
                    data = b""
                if not data:
                    os.close(fd)
                    del self.devices[fd]
                    continue
                usable = len(data) - len(data) % EVENT_SIZE
                for _, _, kind, code, value in struct.iter_unpack(EVENT_FORMAT, data[:usable]):
                    if kind == EV_KEY and value == 1 and code == self.hotkey:
                        self.presses.put(code)


def vary(amount):
    """Zufallswert in +/- amount; kleine Abweichungen sind haeufiger."""
    return random.triangular(-amount, amount, 0) if amount > 0 else 0.0


class Clicker:
    """Klickschleife; alle Zeiten in Sekunden."""

    def __init__(self, output):
        self.output = output
        self.stop_event = threading.Event()
        self.thread = None
        self.count = 0
        self.begin = 0.0
        self.duration = 0.0
        self.reason = ""

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self, code, interval, duration, hold, jitter, delay):
        self.stop_event.clear()
        self.count = 0
        self.duration = duration
        self.reason = "Gestoppt"
        self.begin = time.monotonic() + delay
        self.thread = threading.Thread(
            target=self._run, args=(code, interval, hold, jitter), daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()

    def _run(self, code, interval, hold, jitter):
        try:
            if self.stop_event.wait(max(0.0, self.begin - time.monotonic())):
                return
            next_press = time.monotonic()
            while not self.stop_event.is_set():
                if self.duration > 0 and time.monotonic() - self.begin >= self.duration:
                    self.reason = "Dauer erreicht"
                    return
                cur_interval = max(0.001, interval + vary(jitter))
                cur_hold = max(0.0, hold + vary(jitter))
                if cur_hold >= cur_interval:
                    cur_hold = cur_interval / 2
                try:
                    self.output.send(code, 1)
                    self.stop_event.wait(cur_hold)
                finally:
                    self.output.send(code, 0)  # Taste nie gedrueckt haengen lassen
                self.count += 1
                # Nach einer Verzoegerung nicht mit einem Klick-Schwall aufholen
                next_press = max(next_press + cur_interval, time.monotonic())
                wait = next_press - time.monotonic()
                if self.duration > 0:
                    wait = min(wait, self.begin + self.duration - time.monotonic())
                self.stop_event.wait(max(0.0, wait))
        except OSError as error:
            self.reason = "Fehler beim Senden: %s" % error


def run_gui():
    import tkinter as tk
    from tkinter import messagebox, ttk

    root = tk.Tk()
    root.title("Autoclicker")
    root.resizable(False, False)
    root.attributes("-topmost", True)

    try:
        output = Output()
    except OSError as error:
        root.withdraw()
        messagebox.showerror(
            "Autoclicker",
            "Kein Zugriff auf /dev/uinput:\n%s\n\n"
            "Bitte einmalig im Terminal ausführen:\nbash einrichten.sh" % error)
        return 1

    clicker = Clicker(output)
    listener = HotkeyListener()
    listener.start()

    keys = build_key_list()
    names = [name for _, name in keys]
    frame = ttk.Frame(root, padding=12)
    frame.grid()
    inputs = []

    def add_row(row, text, widget):
        ttk.Label(frame, text=text).grid(row=row, column=0, sticky="w", pady=4, padx=(0, 12))
        widget.grid(row=row, column=1, sticky="ew", pady=4)

    def combo(default):
        box = ttk.Combobox(frame, values=names, state="readonly", width=24, height=20)
        box.current(default)
        inputs.append((box, "readonly"))
        return box

    def number(low, high, default):
        box = ttk.Spinbox(frame, from_=low, to=high, width=24)
        box.set(default)
        inputs.append((box, "normal"))
        return box

    cb_key = combo(0)
    add_row(0, "Taste:", cb_key)
    sp_interval = number(1, 3600000, 100)
    add_row(1, "Intervall (ms):", sp_interval)
    sp_duration = number(0, 86400, 0)
    add_row(2, "Dauer (s, 0 = endlos):", sp_duration)
    sp_hold = number(0, 10000, 30)
    add_row(3, "Haltedauer (ms):", sp_hold)
    cb_hotkey = combo([code for code, _ in keys].index(KEY_F6))
    add_row(4, "Start/Stop-Taste:", cb_hotkey)

    natural = tk.BooleanVar(value=False)
    sp_jitter = ttk.Spinbox(frame, from_=1, to=1000, width=24)
    sp_jitter.set(10)
    chk_natural = ttk.Checkbutton(frame, text="Natürlich (± ms):", variable=natural)
    chk_natural.grid(row=5, column=0, sticky="w", pady=4, padx=(0, 12))
    sp_jitter.grid(row=5, column=1, sticky="ew", pady=4)
    inputs.append((chk_natural, "normal"))

    button = ttk.Button(frame)
    button.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(10, 4), ipady=5)
    status = tk.StringVar(value="Gestoppt")
    ttk.Label(frame, textvariable=status, wraplength=340).grid(
        row=7, column=0, columnspan=2, sticky="w")

    was_running = [False]

    def set_inputs(enabled):
        for widget, normal_state in inputs:
            widget.configure(state=normal_state if enabled else "disabled")
        sp_jitter.configure(state="normal" if enabled and natural.get() else "disabled")

    chk_natural.configure(command=lambda: set_inputs(True))
    set_inputs(True)

    def read_number(widget, label, low, high):
        try:
            value = float(widget.get().strip().replace(",", "."))
        except ValueError:
            value = None
        if value is None or not low <= value <= high:
            raise ValueError("%s: bitte eine Zahl von %d bis %d eingeben." % (label, low, high))
        return value

    def toggle(delay):
        if clicker.running:
            clicker.stop()
            return
        code = keys[cb_key.current()][0]
        if code == keys[cb_hotkey.current()][0]:
            status.set("Start/Stop-Taste und geklickte Taste müssen verschieden sein.")
            return
        try:
            interval = read_number(sp_interval, "Intervall", 1, 3600000) / 1000
            duration = read_number(sp_duration, "Dauer", 0, 86400)
            hold = read_number(sp_hold, "Haltedauer", 0, 10000) / 1000
            jitter = read_number(sp_jitter, "Natürlich", 1, 1000) / 1000 if natural.get() else 0.0
        except ValueError as error:
            status.set(str(error))
            return
        clicker.start(code, interval, duration, hold, jitter, delay)
        was_running[0] = True
        set_inputs(False)

    # Per Button liegt der Fokus hier -> 3 s Zeit, um ins Spiel zu wechseln.
    button.configure(command=lambda: toggle(BUTTON_START_DELAY))

    def tick():
        listener.hotkey = keys[cb_hotkey.current()][0]
        while True:
            try:
                code = listener.presses.get_nowait()
            except queue.Empty:
                break
            if code == listener.hotkey:
                toggle(0.0)

        hot_name = names[cb_hotkey.current()]
        if clicker.running:
            button.configure(text="Stop (%s)" % hot_name)
            elapsed = time.monotonic() - clicker.begin
            if elapsed < 0:
                status.set("Start in %.1f s – jetzt ins Spiel klicken!" % -elapsed)
            elif clicker.duration > 0:
                status.set("Läuft – noch %.1f s, %d Klicks"
                           % (max(0.0, clicker.duration - elapsed), clicker.count))
            else:
                status.set("Läuft – %.1f s, %d Klicks" % (elapsed, clicker.count))
        else:
            button.configure(text="Start (%s)" % hot_name)
            if was_running[0]:
                was_running[0] = False
                set_inputs(True)
                status.set("%s – %d Klicks" % (clicker.reason, clicker.count))
        root.after(20, tick)

    def check_access():
        if listener.denied:
            status.set("Start/Stop-Taste ohne Zugriff auf /dev/input – "
                       "bitte einmalig „bash einrichten.sh“ ausführen.")

    root.after(1000, check_access)
    tick()
    try:
        root.mainloop()
    finally:
        clicker.stop()
        if clicker.thread is not None:
            clicker.thread.join(timeout=2)
        output.close()
    return 0


def self_test():
    """Sendet F24 ueber die Klickschleife und liest sie vom virtuellen Geraet zurueck."""
    ok = True
    try:
        import tkinter  # noqa: F401
        print("[OK]     tkinter ist installiert")
    except ImportError:
        print("[FEHLER] tkinter fehlt")
        ok = False
    try:
        output = Output()
    except OSError as error:
        print("[FEHLER] /dev/uinput: %s -> bash einrichten.sh" % error)
        return 1
    print("[OK]     Virtuelle Tastatur und Maus erstellt")
    fd = None
    try:
        time.sleep(1)  # udev Zeit geben, Rechte zu setzen
        listener = HotkeyListener()
        listener.rescan()
        if listener.denied:
            print("[FEHLER] Kein Lesezugriff auf /dev/input -> bash einrichten.sh")
            return 1
        print("[OK]     Start/Stop-Taste kann gelesen werden")
        for path in listener.ignored:
            candidate = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            name = fcntl.ioctl(candidate, EVIOCGNAME_256, bytes(256))
            if name.startswith((DEVICE_PREFIX + " Tastatur").encode()):
                fd = candidate
                break
            os.close(candidate)
        if fd is None:
            print("[FEHLER] Virtuelle Tastatur nicht gefunden")
            return 1
        clicker = Clicker(output)
        clicker.start(KEY_F24, 0.05, 0.5, 0.01, 0.005, 0.0)
        clicker.thread.join()
        downs = ups = 0
        while select.select([fd], [], [], 0.2)[0]:
            data = os.read(fd, EVENT_SIZE * 64)
            for _, _, kind, code, value in struct.iter_unpack(EVENT_FORMAT, data):
                if kind == EV_KEY and code == KEY_F24:
                    downs += value == 1
                    ups += value == 0
        good = clicker.count > 0 and downs == ups == clicker.count
        print("[%s] Gesendet: %d, gedrückt: %d, losgelassen: %d"
              % ("OK]    " if good else "FEHLER", clicker.count, downs, ups))
        return 0 if ok and good else 1
    finally:
        if fd is not None:
            os.close(fd)
        output.close()


if __name__ == "__main__":
    if "--test" in sys.argv[1:]:
        sys.exit(self_test())
    try:
        import tkinter  # noqa: F401
    except ImportError:
        sys.exit("tkinter fehlt. Bitte einmalig ausführen: bash einrichten.sh")
    sys.exit(run_gui())
