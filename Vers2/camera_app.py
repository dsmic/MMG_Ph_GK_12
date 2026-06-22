import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
import numpy as np
import threading
import time
import os
import json

# ── Palette ───────────────────────────────────────────────────────────────────
BG        = "#0d0f14"
PANEL     = "#13161d"
ACCENT    = "#00c8ff"
ACCENT2   = "#ff6b35"
TEXT      = "#e8eaf0"
TEXT_DIM  = "#5a6070"
BORDER    = "#1e2330"
GREEN     = "#00e5a0"
RED       = "#ff4060"
YELLOW    = "#ffd060"
PURPLE    = "#b06aff"

PROFILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "camera_profile.json")

PROFILE_PROPS = {
    "auto_exposure": cv2.CAP_PROP_AUTO_EXPOSURE,
    "exposure":      cv2.CAP_PROP_EXPOSURE,
    "gain":          cv2.CAP_PROP_GAIN,
    "brightness":    cv2.CAP_PROP_BRIGHTNESS,
    "contrast":      cv2.CAP_PROP_CONTRAST,
    "sharpness":     cv2.CAP_PROP_SHARPNESS,
    "saturation":    cv2.CAP_PROP_SATURATION,
    "fps":           cv2.CAP_PROP_FPS,
}

# ── Blending modes ────────────────────────────────────────────────────────────
def _bl_normal(b, n):       return n
def _bl_average(b, n):      return (b + n) * 0.5
def _bl_maximum(b, n):      return np.maximum(b, n)
def _bl_minimum(b, n):      return np.minimum(b, n)
def _bl_add(b, n):          return b + n
def _bl_subtract(b, n):     return b - n
def _bl_diff(b, n):         return np.abs(b - n)
def _bl_exclusion(b, n):    return b + n - 2.0 * b * n
def _bl_multiply(b, n):     return b * n
def _bl_divide(b, n):       return np.where(n > 1e-6, b / n, 1.0)
def _bl_screen(b, n):       return 1.0 - (1.0 - b) * (1.0 - n)
def _bl_overlay(b, n):
    return np.where(b < 0.5, 2.0*b*n, 1.0 - 2.0*(1.0-b)*(1.0-n))
def _bl_hard_light(b, n):
    return np.where(n < 0.5, 2.0*b*n, 1.0 - 2.0*(1.0-b)*(1.0-n))
def _bl_soft_light(b, n):
    return (1.0 - 2.0*n) * b*b + 2.0*n*b
def _bl_dodge(b, n):
    return np.where((1.0-n) > 1e-6, np.clip(b/(1.0-n), 0, 1), 1.0)
def _bl_burn(b, n):
    return np.where(n > 1e-6, 1.0 - np.clip((1.0-b)/n, 0, 1), 0.0)
def _bl_linear_dodge(b, n): return b + n
def _bl_linear_burn(b, n):  return b + n - 1.0
def _bl_vivid_light(b, n):
    return np.where(n < 0.5,
                    np.where(n > 1e-6, 1.0-(1.0-b)/(2.0*n), 0.0),
                    np.where((1.0-n) > 1e-6, b/(2.0*(1.0-n)), 1.0))
def _bl_pin_light(b, n):
    return np.where(n < 0.5, np.minimum(b, 2.0*n), np.maximum(b, 2.0*n-1.0))
def _bl_hard_mix(b, n):
    return np.where(b + n >= 1.0, 1.0, 0.0).astype(np.float32)

BLEND_MODES = [
    ("normal",       "Normal",         "Nur aktueller Frame sichtbar",                            _bl_normal),
    ("average",      "Durchschnitt",   "Mittelt Buffer und neuen Frame - weicher Ghosting-Effekt", _bl_average),
    ("maximum",      "Maximum",        "Hellste Pixel gewinnen - ideal fuer Lichtspuren",          _bl_maximum),
    ("minimum",      "Minimum",        "Dunkelste Pixel gewinnen - Schattenpfade",                 _bl_minimum),
    ("add",          "Addition",       "Pixel addieren - Ueberbelichtung bei langen Zeiten",       _bl_add),
    ("subtract",     "Subtraktion",    "Neuen Frame vom Buffer abziehen - Invertiertes Licht",     _bl_subtract),
    ("difference",   "Differenz",      "Absoluter Unterschied - Bewegungsdetektion",               _bl_diff),
    ("exclusion",    "Exklusion",      "Weichere Differenz, Grau bei Gleichheit",                  _bl_exclusion),
    ("multiply",     "Multiplikation", "Dunkler - gemeinsame dunkle Bereiche bleiben",             _bl_multiply),
    ("divide",       "Division",       "Buffer durch Frame teilen - Aufhellung",                   _bl_divide),
    ("screen",       "Screen",         "Aufhellen ohne Ueberbelichtung - sanfte Lichtspuren",      _bl_screen),
    ("overlay",      "Overlay",        "Kontrast staerken - dunkel dunkler, hell heller",          _bl_overlay),
    ("hard_light",   "Hard Light",     "Overlay mit vertauschten Schichten",                       _bl_hard_light),
    ("soft_light",   "Soft Light",     "Weiches Overlay - weniger extremes Ergebnis",              _bl_soft_light),
    ("dodge",        "Dodge (Color)",  "Helle Bereiche aufhellen - Lichtverstaerkung",             _bl_dodge),
    ("burn",         "Burn (Color)",   "Dunkle Bereiche verdunkeln - Schattenvertiefung",          _bl_burn),
    ("linear_dodge", "Linear Dodge",   "Gleich wie Addition (Add)",                                _bl_linear_dodge),
    ("linear_burn",  "Linear Burn",    "Abdunkeln durch Verschiebung",                             _bl_linear_burn),
    ("vivid_light",  "Vivid Light",    "Burn/Dodge kombiniert je nach Helligkeit",                 _bl_vivid_light),
    ("pin_light",    "Pin Light",      "Min/Max kombiniert - flackernder Effekt",                  _bl_pin_light),
    ("hard_mix",     "Hard Mix",       "Posterisierung - nur Schwarz oder Weiss",                  _bl_hard_mix),
]
BLEND_DICT = {m[0]: m for m in BLEND_MODES}


def probe_property(cap, prop_id):
    val = cap.get(prop_id)
    return val != -1.0, val

def list_cameras(max_index=8):
    found = []
    for i in range(max_index):
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if cap.isOpened():
            found.append(i)
            cap.release()
    return found

def fourcc_str(code):
    return "".join(chr((int(code) >> (8*i)) & 0xFF) for i in range(4))


def make_label(parent, text, size=10, bold=False, color=TEXT, **kw):
    weight = "bold" if bold else "normal"
    return tk.Label(parent, text=text, bg=PANEL,
                    font=("Consolas", size, weight), fg=color, **kw)

def make_entry(parent, width=8, **kw):
    return tk.Entry(parent, bg="#1a1e2a", fg=TEXT, insertbackground=ACCENT,
                    relief="flat", bd=4, font=("Consolas", 10),
                    highlightthickness=1, highlightcolor=ACCENT,
                    highlightbackground=BORDER, width=width, **kw)

def make_button(parent, text, cmd, accent=False, small=False, **kw):
    bg_col = ACCENT if accent else "#1e2330"
    fg_col = "#000"  if accent else TEXT
    size   = 9 if small else 10
    bg_col = kw.pop("bg", bg_col)
    fg_col = kw.pop("fg", fg_col)
    return tk.Button(parent, text=text, command=cmd,
                     bg=bg_col, fg=fg_col, activebackground=ACCENT2,
                     activeforeground="#000", relief="flat", bd=0,
                     font=("Consolas", size, "bold"),
                     cursor="hand2", padx=8, pady=4, **kw)

def separator(parent):
    f = tk.Frame(parent, bg=BORDER, height=1)
    f.pack(fill="x", pady=(8, 8))

def section_header(parent, text):
    f = tk.Frame(parent, bg=PANEL)
    f.pack(fill="x", pady=(10, 2))
    tk.Label(f, text="▸ " + text, bg=PANEL, fg=ACCENT,
             font=("Consolas", 9, "bold")).pack(side="left")


class CameraApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PhotEx  -  Physics Camera Tool")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)
        self.root.minsize(920, 580)

        self.cap               = None
        self.running           = False
        self.thread            = None
        self.current_frame     = None
        self.lock              = threading.Lock()
        self.cam_indices       = []

        self.lx_active         = False
        self.lx_buffer         = None
        self.lx_frame_count    = 0
        self.lx_duration_s     = 2.0
        self.lx_start_time     = None
        self.lx_frozen         = False
        self.lx_frozen_frame   = None
        self.blend_key         = "maximum"

        self.digital_fps_active = False
        self._last_frame_time   = 0.0

        self._build_ui()
        self._scan_cameras()

    def _build_ui(self):
        self.left  = tk.Frame(self.root, bg=BG)
        self.right = tk.Frame(self.root, bg=PANEL, width=292)
        self.left.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        self.right.pack(side="right", fill="y", padx=8, pady=8)
        self.right.pack_propagate(False)

        self.canvas = tk.Canvas(self.left, bg="#070a0f",
                                highlightthickness=1, highlightbackground=BORDER)
        self.canvas.pack(fill="both", expand=True)

        self.status_var = tk.StringVar(value="● Kein Geraet verbunden")
        tk.Label(self.left, textvariable=self.status_var,
                 bg="#0a0c11", fg=TEXT_DIM,
                 font=("Consolas", 8), anchor="w", padx=6, pady=3
                 ).pack(fill="x", side="bottom")

        self._build_right_panel()

    def _build_right_panel(self):
        rp = self.right

        tk.Label(rp, text="PhotEx", bg=PANEL, fg=ACCENT,
                 font=("Consolas", 16, "bold")).pack(pady=(14, 0))
        tk.Label(rp, text="Physics Camera Tool", bg=PANEL, fg=TEXT_DIM,
                 font=("Consolas", 8)).pack()
        separator(rp)

        # Geraet
        section_header(rp, "GERAET")
        dev_row = tk.Frame(rp, bg=PANEL)
        dev_row.pack(fill="x", padx=8, pady=2)
        self.cam_combo = ttk.Combobox(dev_row, state="readonly", width=10,
                                      font=("Consolas", 9))
        self._style_combo(self.cam_combo)
        self.cam_combo.pack(side="left", fill="x", expand=True)
        make_button(dev_row, "↺", self._scan_cameras, small=True).pack(side="left", padx=(4, 0))
        make_button(dev_row, "Verbinden", self._connect_camera, accent=True,
                    small=True).pack(side="left", padx=(4, 0))
        separator(rp)

        # Bildqualitaet
        section_header(rp, "BILDQUALITAET")
        res_row = tk.Frame(rp, bg=PANEL)
        res_row.pack(fill="x", padx=8, pady=2)
        make_label(res_row, "Aufloesung", 9).pack(side="left")
        self.res_combo = ttk.Combobox(res_row, state="readonly", width=11,
                                      font=("Consolas", 9),
                                      values=["640x480","800x600","1280x720",
                                              "1920x1080","3840x2160"])
        self._style_combo(self.res_combo)
        self.res_combo.set("1280x720")
        self.res_combo.pack(side="right")
        self.res_combo.bind("<<ComboboxSelected>>", self._apply_resolution)

        fourcc_row = tk.Frame(rp, bg=PANEL)
        fourcc_row.pack(fill="x", padx=8, pady=(4, 2))
        make_label(fourcc_row, "Pixelformat", 9).pack(side="left")
        self.fourcc_combo = ttk.Combobox(fourcc_row, state="readonly", width=7,
                                         font=("Consolas", 9),
                                         values=["Auto", "MJPG", "YUY2", "YUYV"])
        self._style_combo(self.fourcc_combo)
        self.fourcc_combo.set("YUY2")
        self.fourcc_combo.pack(side="right")
        self.fourcc_combo.bind("<<ComboboxSelected>>", self._apply_fourcc)
        self.fourcc_status = make_label(rp, "", 7, color=TEXT_DIM)
        self.fourcc_status.pack(fill="x", padx=8)
        separator(rp)

        # Kamera-Processing
        section_header(rp, "KAMERA-PROCESSING")
        tk.Label(rp, text="Setzt Gain/Schaerfe/Kontrast auf 0.\nViele Kameras ignorieren das.",
                 bg=PANEL, fg=TEXT_DIM, font=("Consolas", 7),
                 justify="left", anchor="w").pack(fill="x", padx=8, pady=(0, 4))
        proc_row = tk.Frame(rp, bg=PANEL)
        proc_row.pack(fill="x", padx=8, pady=2)
        make_button(proc_row, "Minimal Processing",
                    self._apply_minimal_processing,
                    bg="#1e2330", fg=YELLOW, small=True).pack(side="left")
        self.profile_btn = make_button(proc_row, "↩ Profil",
                                       self._restore_profile,
                                       bg="#1e2330", fg=TEXT_DIM, small=True)
        self.profile_btn.pack(side="right")
        self._update_profile_btn()
        separator(rp)

        # FPS
        section_header(rp, "FPS")
        fps_a_row = tk.Frame(rp, bg=PANEL)
        fps_a_row.pack(fill="x", padx=8, pady=2)
        self.fps_a_lbl = make_label(fps_a_row, "Analog (UVC)", 9, color=TEXT_DIM)
        self.fps_a_lbl.pack(side="left")
        self.fps_a_val = make_label(fps_a_row, "-", 9, color=TEXT_DIM)
        self.fps_a_val.pack(side="right")
        self.fps_a_slider = tk.Scale(rp, from_=1, to=120, orient="horizontal",
                                     bg=PANEL, fg=TEXT_DIM, troughcolor=BORDER,
                                     highlightthickness=0, font=("Consolas", 8),
                                     command=self._analog_fps_changed, state="disabled",
                                     activebackground=ACCENT, sliderrelief="flat")
        self.fps_a_slider.pack(fill="x", padx=8)
        fps_d_row = tk.Frame(rp, bg=PANEL)
        fps_d_row.pack(fill="x", padx=8, pady=(6, 2))
        make_label(fps_d_row, "Digital (Force)", 9).pack(side="left")
        self.fps_d_var = tk.BooleanVar(value=False)
        tk.Checkbutton(fps_d_row, variable=self.fps_d_var, bg=PANEL,
                       fg=ACCENT, activebackground=PANEL, selectcolor="#1a1e2a",
                       relief="flat", command=self._toggle_digital_fps).pack(side="right")
        fps_d_entry_row = tk.Frame(rp, bg=PANEL)
        fps_d_entry_row.pack(fill="x", padx=8, pady=2)
        make_label(fps_d_entry_row, "Ziel-FPS:", 9, color=TEXT_DIM).pack(side="left")
        self.fps_d_entry = make_entry(fps_d_entry_row, width=6)
        self.fps_d_entry.insert(0, "10")
        self.fps_d_entry.pack(side="right")
        separator(rp)

        # Belichtungszeit
        section_header(rp, "BELICHTUNGSZEIT")
        exp_a_row = tk.Frame(rp, bg=PANEL)
        exp_a_row.pack(fill="x", padx=8, pady=2)
        self.exp_a_lbl = make_label(exp_a_row, "Analog (UVC)", 9, color=TEXT_DIM)
        self.exp_a_lbl.pack(side="left")
        self.exp_a_val = make_label(exp_a_row, "-", 9, color=TEXT_DIM)
        self.exp_a_val.pack(side="right")
        self.exp_a_slider = tk.Scale(rp, from_=-13, to=0, orient="horizontal",
                                     bg=PANEL, fg=TEXT_DIM, troughcolor=BORDER,
                                     highlightthickness=0, font=("Consolas", 8),
                                     command=self._analog_exp_changed, state="disabled",
                                     activebackground=ACCENT2, sliderrelief="flat")
        self.exp_a_slider.pack(fill="x", padx=8)
        self.exp_autoexp_var = tk.BooleanVar(value=True)
        autoexp_row = tk.Frame(rp, bg=PANEL)
        autoexp_row.pack(fill="x", padx=8)
        tk.Checkbutton(autoexp_row, text="Auto-Exposure", variable=self.exp_autoexp_var,
                       bg=PANEL, fg=TEXT_DIM, activebackground=PANEL,
                       selectcolor="#1a1e2a", font=("Consolas", 8),
                       command=self._toggle_auto_exposure).pack(side="left")

        # Digitale Belichtung
        separator(rp)
        section_header(rp, "DIGITALE BELICHTUNG")
        blend_row = tk.Frame(rp, bg=PANEL)
        blend_row.pack(fill="x", padx=8, pady=(2, 0))
        make_label(blend_row, "Blending-Modus", 9, bold=True, color=PURPLE).pack(side="left")
        self.blend_combo = ttk.Combobox(rp, state="readonly", font=("Consolas", 9),
                                        width=20, values=[m[1] for m in BLEND_MODES])
        self._style_combo(self.blend_combo)
        self.blend_combo.current(2)
        self.blend_combo.pack(fill="x", padx=8, pady=(2, 0))
        self.blend_combo.bind("<<ComboboxSelected>>", self._blend_changed)
        self.blend_hint = tk.Label(rp, text=BLEND_MODES[2][2],
                                   bg=PANEL, fg=TEXT_DIM, font=("Consolas", 7),
                                   anchor="w", wraplength=268, justify="left")
        self.blend_hint.pack(fill="x", padx=8, pady=(2, 6))

        lx_dur_row = tk.Frame(rp, bg=PANEL)
        lx_dur_row.pack(fill="x", padx=8, pady=2)
        make_label(lx_dur_row, "Dauer (s):", 9, color=TEXT_DIM).pack(side="left")
        self.lx_entry = make_entry(lx_dur_row, width=6)
        self.lx_entry.insert(0, "2.0")
        self.lx_entry.pack(side="right")

        lx_btn_row = tk.Frame(rp, bg=PANEL)
        lx_btn_row.pack(fill="x", padx=8, pady=4)
        self.lx_btn = make_button(lx_btn_row, "▶  Starten", self._toggle_lx, accent=True)
        self.lx_btn.pack(side="left")
        self.lx_status = make_label(lx_btn_row, "", 8, color=YELLOW)
        self.lx_status.pack(side="right")

        self.lx_progress_var = tk.DoubleVar(value=0)
        self.lx_progress = ttk.Progressbar(rp, variable=self.lx_progress_var, maximum=100)
        self.lx_progress.pack(fill="x", padx=8, pady=(0, 4))
        self._style_progress()

        self.lx_action_row = tk.Frame(rp, bg=PANEL)
        self.lx_action_row.pack(fill="x", padx=8, pady=(0, 6))
        self.lx_save_btn    = make_button(self.lx_action_row, "💾  Speichern",
                                          self._save_frozen, accent=True)
        self.lx_discard_btn = make_button(self.lx_action_row, "✕  Verwerfen",
                                          self._discard_frozen, bg=RED, fg="#fff")
        self.lx_save_btn.pack_forget()
        self.lx_discard_btn.pack_forget()

        separator(rp)
        bottom = tk.Frame(rp, bg=PANEL)
        bottom.pack(fill="x", padx=8, pady=4)
        make_button(bottom, "Trennen", self._disconnect_camera).pack(side="left")
        self.fps_live_lbl = make_label(bottom, "- fps", 8, color=TEXT_DIM)
        self.fps_live_lbl.pack(side="right")

    def _style_combo(self, cb):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox",
                        fieldbackground="#1a1e2a", background=PANEL,
                        foreground=TEXT, arrowcolor=ACCENT,
                        bordercolor=BORDER, lightcolor=BORDER,
                        darkcolor=BORDER, selectbackground=ACCENT,
                        selectforeground="#000", padding=4)
        style.map("TCombobox", fieldbackground=[("readonly", "#1a1e2a")])

    def _style_progress(self):
        style = ttk.Style()
        style.configure("TProgressbar", troughcolor=BORDER,
                        background=ACCENT2, bordercolor=BORDER,
                        lightcolor=ACCENT2, darkcolor=ACCENT2, thickness=6)

    # Profile
    def _read_profile(self):
        if not os.path.exists(PROFILE_PATH):
            return None
        try:
            with open(PROFILE_PATH, "r") as f:
                return json.load(f)
        except Exception:
            return None

    def _write_profile(self, data):
        with open(PROFILE_PATH, "w") as f:
            json.dump(data, f, indent=2)

    def _snapshot_current_props(self):
        if not self.cap:
            return {}
        return {key: self.cap.get(prop_id) for key, prop_id in PROFILE_PROPS.items()}

    def _update_profile_btn(self):
        exists = os.path.exists(PROFILE_PATH)
        self.profile_btn.config(fg=GREEN if exists else TEXT_DIM,
                                cursor="hand2" if exists else "arrow")

    def _apply_minimal_processing(self):
        if not self.cap:
            self._set_status("Keine Kamera verbunden.")
            return
        current = self._snapshot_current_props()
        self._write_profile(current)
        self._update_profile_btn()

        self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
        self.cap.set(cv2.CAP_PROP_GAIN,       0)
        self.cap.set(cv2.CAP_PROP_BRIGHTNESS, 0)
        self.cap.set(cv2.CAP_PROP_CONTRAST,   0)
        self.cap.set(cv2.CAP_PROP_SHARPNESS,  0)
        self.cap.set(cv2.CAP_PROP_SATURATION, 0)

        ignored = [name for name, (prop_id, target) in
                   {"gain":(cv2.CAP_PROP_GAIN,0),"sharpness":(cv2.CAP_PROP_SHARPNESS,0),
                    "contrast":(cv2.CAP_PROP_CONTRAST,0)}.items()
                   if abs(self.cap.get(prop_id) - target) > 1]
        if ignored:
            self._set_status("Preset aktiv - ignoriert: " + ", ".join(ignored))
        else:
            self._set_status("✓ Minimal Processing aktiv. Profil gespeichert.")

    def _restore_profile(self):
        profile = self._read_profile()
        if not profile:
            messagebox.showinfo("Kein Profil",
                                "Keine gespeicherten Werte gefunden.\n"
                                "Druecke zuerst 'Minimal Processing'.")
            return
        if not self.cap:
            self._set_status("Keine Kamera verbunden.")
            return
        for key, prop_id in PROFILE_PROPS.items():
            if key in profile:
                self.cap.set(prop_id, profile[key])
        supp, val = probe_property(self.cap, cv2.CAP_PROP_FPS)
        if supp and val > 0:
            self.fps_a_slider.set(int(val))
            self.fps_a_val.config(text=f"{int(val)} fps")
        supp_exp, val_exp = probe_property(self.cap, cv2.CAP_PROP_EXPOSURE)
        if supp_exp:
            self.exp_a_slider.set(int(val_exp))
            self.exp_a_val.config(text=f"2^{int(val_exp)} s")
        self._set_status("✓ Kameraprofil wiederhergestellt.")

    # FOURCC
    def _apply_fourcc(self, _event=None):
        if not self.cap:
            return
        choice = self.fourcc_combo.get()
        if choice == "Auto":
            self.fourcc_status.config(text="Format: automatisch", fg=TEXT_DIM)
            return
        code = cv2.VideoWriter_fourcc(*choice.ljust(4)[:4])
        self.cap.set(cv2.CAP_PROP_FOURCC, code)
        actual_str = fourcc_str(int(self.cap.get(cv2.CAP_PROP_FOURCC))).strip('\x00')
        if actual_str.upper() == choice.upper():
            self.fourcc_status.config(text=f"✓ Format: {actual_str}", fg=GREEN)
        else:
            self.fourcc_status.config(text=f"Kamera nutzt: {actual_str} (Fallback)", fg=YELLOW)

    # Camera management
    def _scan_cameras(self):
        self._set_status("Suche Kameras ...")
        self.root.after(50, self._do_scan)

    def _do_scan(self):
        self.cam_indices = list_cameras()
        names = [f"Kamera {i}" for i in self.cam_indices]
        self.cam_combo["values"] = names
        if names:
            self.cam_combo.current(0)
            self._set_status(f"Gefunden: {len(names)} Geraet(e). Bitte verbinden.")
        else:
            self.cam_combo.set("")
            self._set_status("Keine Kamera gefunden.")

    def _connect_camera(self):
        sel = self.cam_combo.current()
        if sel < 0 or sel >= len(self.cam_indices):
            self._set_status("Kein Geraet ausgewaehlt.")
            return
        self._disconnect_camera()
        idx = self.cam_indices[sel]
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
        if not cap.isOpened():
            self._set_status(f"Kamera {idx} konnte nicht geoeffnet werden.")
            return
        self.cap = cap
        self._apply_resolution()
        self._apply_fourcc()
        self._probe_uvc_caps()
        self._update_profile_btn()
        self.running = True
        self.thread  = threading.Thread(target=self._capture_loop, daemon=True)
        self.thread.start()
        self._set_status(f"● Kamera {idx} verbunden")

    def _disconnect_camera(self):
        self.running   = False
        self.lx_active = False
        self.lx_frozen = False
        if self.thread:
            self.thread.join(timeout=2)
        if self.cap:
            self.cap.release()
            self.cap = None
        self.canvas.delete("all")
        self.fourcc_status.config(text="", fg=TEXT_DIM)
        self._set_status("Getrennt.")

    def _apply_resolution(self, _event=None):
        if not self.cap:
            return
        txt = self.res_combo.get().replace("x", "x")
        try:
            w, h = [int(v) for v in txt.split("x")]
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  w)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        except Exception:
            pass

    def _probe_uvc_caps(self):
        if not self.cap:
            return
        supp, val = probe_property(self.cap, cv2.CAP_PROP_FPS)
        if supp and val > 0:
            self.fps_a_slider.config(state="normal", fg=TEXT,
                                     troughcolor="#1e2330", activebackground=ACCENT)
            self.fps_a_slider.set(int(val))
            self.fps_a_val.config(text=f"{int(val)} fps", fg=ACCENT)
            self.fps_a_lbl.config(fg=TEXT)
        else:
            self.fps_a_slider.config(state="disabled", fg=TEXT_DIM, troughcolor=BORDER)
            self.fps_a_val.config(text="nicht unterstuetzt", fg=TEXT_DIM)
        supp_exp, val_exp = probe_property(self.cap, cv2.CAP_PROP_EXPOSURE)
        if supp_exp:
            self.exp_a_slider.config(state="normal", fg=TEXT,
                                     troughcolor="#1e2330", activebackground=ACCENT2)
            self.exp_a_slider.set(int(val_exp))
            self.exp_a_val.config(text=f"2^{int(val_exp)} s", fg=ACCENT2)
            self.exp_a_lbl.config(fg=TEXT)
        else:
            self.exp_a_slider.config(state="disabled")
            self.exp_a_val.config(text="nicht unterstuetzt", fg=TEXT_DIM)
            self.exp_a_lbl.config(fg=TEXT_DIM)
        actual_str = fourcc_str(int(self.cap.get(cv2.CAP_PROP_FOURCC))).strip('\x00')
        self.fourcc_status.config(text=f"Aktiv: {actual_str}", fg=TEXT_DIM)

    def _analog_fps_changed(self, val):
        if self.cap:
            self.cap.set(cv2.CAP_PROP_FPS, float(val))
            self.fps_a_val.config(text=f"{val} fps")

    def _analog_exp_changed(self, val):
        if self.cap:
            self.cap.set(cv2.CAP_PROP_EXPOSURE, float(val))
            self.exp_a_val.config(text=f"2^{val} s")

    def _toggle_auto_exposure(self):
        if not self.cap:
            return
        if self.exp_autoexp_var.get():
            self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)
            self.exp_a_slider.config(state="disabled")
        else:
            self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
            _, val = probe_property(self.cap, cv2.CAP_PROP_EXPOSURE)
            self.exp_a_slider.config(state="normal")
            self.exp_a_slider.set(int(val))

    def _toggle_digital_fps(self):
        self.digital_fps_active = self.fps_d_var.get()

    def _blend_changed(self, _event=None):
        idx = self.blend_combo.current()
        self.blend_key = BLEND_MODES[idx][0]
        self.blend_hint.config(text=BLEND_MODES[idx][2])

    def _apply_blend(self, base_f32, new_f32):
        func = BLEND_DICT[self.blend_key][3]
        return np.clip(func(base_f32, new_f32), 0.0, 1.0).astype(np.float32)

    def _toggle_lx(self):
        if not self.cap or not self.running:
            return
        if self.lx_active:
            self._finish_lx()
        else:
            self._start_lx()

    def _start_lx(self):
        try:
            dur = float(self.lx_entry.get())
            if dur <= 0:
                raise ValueError
        except ValueError:
            self._set_status("Ungueltige Belichtungszeit.")
            return
        self.lx_duration_s   = dur
        self.lx_buffer       = None
        self.lx_frame_count  = 0
        self.lx_start_time   = time.time()
        self.lx_active       = True
        self.lx_frozen       = False
        self.lx_frozen_frame = None
        self.lx_btn.config(text="■  Stoppen", bg=RED, fg="#fff")
        self.lx_status.config(text="Sammle Frames ...", fg=YELLOW)
        self.lx_progress_var.set(0)
        self.lx_save_btn.pack_forget()
        self.lx_discard_btn.pack_forget()

    def _finish_lx(self):
        self.lx_active = False
        final = (self.lx_buffer * 255.0).clip(0, 255).astype(np.uint8) if self.lx_buffer is not None else None
        self.lx_frozen_frame = final
        self.lx_frozen       = True
        if final is not None:
            self.root.after(0, lambda: self._draw_frame(final))
        self.lx_btn.config(text="▶  Starten", bg=ACCENT, fg="#000")
        self.lx_status.config(text=f"⏸ Eingefroren  ({self.lx_frame_count} Frames)", fg=GREEN)
        self.lx_progress_var.set(100)
        self.lx_save_btn.pack(side="left", padx=(0, 4))
        self.lx_discard_btn.pack(side="left")

    def _save_frozen(self):
        if self.lx_frozen_frame is None:
            return
        desktop   = os.path.join(os.path.expanduser("~"), "Desktop")
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        mode_name = BLEND_DICT[self.blend_key][1].replace(" ", "_")
        path = filedialog.asksaveasfilename(
            initialdir=desktop,
            initialfile=f"PhotEx_{mode_name}_{timestamp}.png",
            defaultextension=".png",
            filetypes=[("PNG Bild", "*.png"), ("JPEG Bild", "*.jpg"), ("Alle Dateien", "*.*")],
            title="Bild speichern"
        )
        if path:
            cv2.imwrite(path, self.lx_frozen_frame)
            self._set_status(f"Gespeichert: {os.path.basename(path)}")
            self._discard_frozen()

    def _discard_frozen(self):
        self.lx_frozen = False
        self.lx_frozen_frame = None
        self.lx_status.config(text="", fg=YELLOW)
        self.lx_progress_var.set(0)
        self.lx_save_btn.pack_forget()
        self.lx_discard_btn.pack_forget()
        self._set_status("Live-Feed fortgesetzt.")

    def _accumulate_frame(self, frame_bgr):
        new_f32 = frame_bgr.astype(np.float32) / 255.0
        self.lx_buffer = new_f32.copy() if self.lx_buffer is None else self._apply_blend(self.lx_buffer, new_f32)
        self.lx_frame_count += 1
        elapsed = time.time() - self.lx_start_time
        self.root.after(0, lambda p=min(elapsed/self.lx_duration_s*100,100): self.lx_progress_var.set(p))
        if elapsed >= self.lx_duration_s:
            self.root.after(0, self._finish_lx)
        return (self.lx_buffer * 255.0).clip(0, 255).astype(np.uint8)

    def _capture_loop(self):
        fps_counter = 0
        fps_timer   = time.time()
        while self.running:
            if self.lx_frozen:
                self.cap.read()
                time.sleep(0.05)
                continue
            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.05)
                continue
            if self.digital_fps_active:
                try:
                    target = max(0.5, min(float(self.fps_d_entry.get()), 120.0))
                except ValueError:
                    target = 10.0
                wait = 1.0 / target - (time.time() - self._last_frame_time)
                if wait > 0:
                    time.sleep(wait)
            self._last_frame_time = time.time()
            if self.lx_active:
                frame = self._accumulate_frame(frame)
            with self.lock:
                self.current_frame = frame.copy()
            fps_counter += 1
            if time.time() - fps_timer >= 1.0:
                self.root.after(0, lambda f=fps_counter: self.fps_live_lbl.config(text=f"{f} fps live"))
                fps_counter = 0
                fps_timer   = time.time()
            self.root.after(0, self._update_canvas)

    def _draw_frame(self, frame):
        from PIL import Image, ImageTk
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 2 or ch < 2:
            return
        fh, fw  = frame.shape[:2]
        scale   = min(cw / fw, ch / fh)
        nw, nh  = int(fw * scale), int(fh * scale)
        resized = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
        rgb     = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        img     = ImageTk.PhotoImage(Image.fromarray(rgb))
        self.canvas.delete("all")
        self.canvas.create_image((cw - nw) // 2, (ch - nh) // 2, anchor="nw", image=img)
        self.canvas._img = img

    def _update_canvas(self):
        with self.lock:
            if self.current_frame is None:
                return
            frame = self.current_frame.copy()
        self._draw_frame(frame)

    def _set_status(self, msg):
        self.root.after(0, lambda: self.status_var.set(msg))

    def on_close(self):
        self._disconnect_camera()
        self.root.destroy()


def main():
    root = tk.Tk()
    root.configure(bg=BG)
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    W, H = 1100, 700
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"{W}x{H}+{(sw - W) // 2}+{(sh - H) // 2}")
    app = CameraApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()

if __name__ == "__main__":
    main()
