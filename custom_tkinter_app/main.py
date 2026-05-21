from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Optional

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import csv
import tkinter as tk
from tkinter import filedialog

try:
    from PIL import Image, ImageOps, ImageTk
except Exception:
    Image = None
    ImageOps = None
    ImageTk = None

import storage


BASE_DIR = Path(__file__).resolve().parent
STADIUM_IMAGE_CANDIDATES = (
    BASE_DIR / "static" / "rugby-sport-environment-filed.jpg",
    BASE_DIR.parent / "static" / "rugby-sport-environment-filed.jpg",
    BASE_DIR.parent.parent / "static" / "rugby-sport-environment-filed.jpg",
)

# ── Football Pitch Palette ────────────────────────────────────────────────────
# Deep pitch-night backgrounds, turf greens, crisp whites, warm amber accents
APP_BG         = "#0a110d"   # near-black with green tint
PANEL_BG       = "#0e1a12"   # deep turf dark
CARD_BG        = "#112016"   # dark pitch card
CARD_ALT       = "#162b1d"   # slightly lighter card
CARD_HOVER     = "#1c3525"   # hover state
TEXT_PRIMARY   = "#f0f7f2"   # soft white, not harsh
TEXT_SECONDARY = "#7aaa8a"   # muted sage green
ACCENT         = "#4ade80"   # bright pitch green
ACCENT_DARK    = "#16a34a"   # deeper green for hover
ACCENT2        = "#fbbf24"   # amber / golden boot accent
ACCENT2_HOVER  = "#d97706"   # amber hover
SUCCESS        = "#4ade80"
DANGER         = "#f87171"
BORDER         = "#1e3d28"   # subtle green border
BORDER_BRIGHT  = "#2d5c3a"   # visible border
LINE_WHITE     = "#e2ffe8"   # pitch line white-green
CHART_BG       = "#0d1f11"


def money(value: float) -> str:
    return f"{value:,.2f} TND"


def safe_date(value: str) -> str:
    try:
        dt = datetime.strptime(value, "%Y-%m-%d")
        months = {
            "Jan": "Jan", "Feb": "Fév", "Mar": "Mar", "Apr": "Avr",
            "May": "Mai", "Jun": "Juin", "Jul": "Juil", "Aug": "Août",
            "Sep": "Sep", "Oct": "Oct", "Nov": "Nov", "Dec": "Déc"
        }
        day = dt.strftime("%d")
        month = months.get(dt.strftime("%b"), dt.strftime("%b"))
        year = dt.strftime("%Y")
        return f"{day} {month} {year}"
    except Exception:
        return value


@dataclass(slots=True)
class Theme:
    panel:        str = PANEL_BG
    card:         str = CARD_BG
    card_alt:     str = CARD_ALT
    accent:       str = ACCENT
    accent_hover: str = ACCENT_DARK
    accent2:      str = ACCENT2
    text:         str = TEXT_PRIMARY
    muted:        str = TEXT_SECONDARY


# ── Reusable widgets ──────────────────────────────────────────────────────────

class Card(ctk.CTkFrame):
    """Rounded card with optional title/subtitle."""
    def __init__(self, parent, theme: Theme, *, title: str | None = None,
                 subtitle: str | None = None, width: int | None = None,
                 height: int | None = None, alt: bool = False) -> None:
        kw: dict = dict(
            fg_color=theme.card_alt if alt else theme.card,
            corner_radius=18,
            border_width=1,
            border_color=BORDER_BRIGHT,
        )
        if width  is not None: kw["width"]  = width
        if height is not None: kw["height"] = height
        super().__init__(parent, **kw)
        self.grid_propagate(False)
        self.grid_columnconfigure(0, weight=1)
        row = 0
        if title:
            ctk.CTkLabel(self, text=title,
                         font=ctk.CTkFont(size=20, weight="bold"),
                         text_color=theme.text).grid(
                row=row, column=0, sticky="w", padx=22, pady=(20, 0))
            row += 1
        if subtitle:
            ctk.CTkLabel(self, text=subtitle,
                         font=ctk.CTkFont(size=12),
                         text_color=theme.muted,
                         justify="left", wraplength=760).grid(
                row=row, column=0, sticky="w", padx=22, pady=(3, 0))


class Divider(ctk.CTkFrame):
    """Thin horizontal separator line."""
    def __init__(self, parent) -> None:
        super().__init__(parent, height=1, fg_color=BORDER_BRIGHT, corner_radius=0)


class BaseView(ctk.CTkFrame):
    def __init__(self, parent, app: "ReservationApp") -> None:
        super().__init__(parent, fg_color="transparent")
        self.app   = app
        self.theme = app.theme

    def show(self) -> None:
        self.lift()
        self.place(relx=0, rely=0, relwidth=1, relheight=1)

    def hide(self) -> None:
        self.place_forget()


# ── Auth views ────────────────────────────────────────────────────────────────

class AuthView(BaseView):
    """Login screen — centred card with pitch branding."""

    def __init__(self, parent, app: "ReservationApp") -> None:
        super().__init__(parent, app)

        # Branding panel left side
        brand = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=0)
        brand.place(relx=0, rely=0, relwidth=0.42, relheight=1)

        ctk.CTkLabel(brand, text="⚽",
                     font=ctk.CTkFont(size=64)).place(relx=0.5, rely=0.35, anchor="center")
        ctk.CTkLabel(brand, text="Gestionnaire de Terrains",
                     font=ctk.CTkFont(size=26, weight="bold"),
                     text_color=self.theme.text).place(relx=0.5, rely=0.46, anchor="center")
        ctk.CTkLabel(brand, text="Réservation de terrains de football",
                     font=ctk.CTkFont(size=13),
                     text_color=self.theme.muted,
                     wraplength=260, justify="center").place(relx=0.5, rely=0.53, anchor="center")

        # Decorative pitch lines
        canvas = tk.Canvas(brand, bg=CARD_BG, highlightthickness=0)
        canvas.place(relx=0, rely=0.7, relwidth=1, relheight=0.3)
        canvas.after(100, lambda: self._draw_pitch_lines(canvas))

        # Separator
        sep = ctk.CTkFrame(self, width=1, fg_color=BORDER_BRIGHT, corner_radius=0)
        sep.place(relx=0.42, rely=0, relwidth=0.001, relheight=1)

        # Form panel right side
        form_shell = ctk.CTkFrame(self, fg_color="transparent")
        form_shell.place(relx=0.71, rely=0.5, anchor="center")

        ctk.CTkLabel(form_shell, text="Se connecter",
                     font=ctk.CTkFont(size=28, weight="bold"),
                     text_color=self.theme.text).pack(anchor="w", pady=(0, 4))
        ctk.CTkLabel(form_shell, text="Bon retour. Entrez vos identifiants pour continuer.",
                     font=ctk.CTkFont(size=12),
                     text_color=self.theme.muted).pack(anchor="w", pady=(0, 24))

        self.username = self._field(form_shell, "Nom d'utilisateur", icon="👤")
        self.password = self._field(form_shell, "Mot de passe", icon="🔒", show="*")

        ctk.CTkButton(form_shell, text="Se connecter  →",
                      fg_color=ACCENT, hover_color=ACCENT_DARK,
                      text_color="#071009", height=44, corner_radius=12,
                      font=ctk.CTkFont(size=14, weight="bold"),
                      width=340,
                      command=self.login).pack(pady=(20, 0))

        ctk.CTkButton(form_shell, text="Créer un nouveau compte",
                      fg_color="transparent", hover_color=CARD_ALT,
                      text_color=self.theme.muted, height=36, corner_radius=12,
                      border_width=1, border_color=BORDER_BRIGHT,
                      width=340,
                      command=lambda: self.app.show_view("register")).pack(pady=(10, 0))

        self.message = ctk.CTkLabel(form_shell, text="", text_color=DANGER,
                                    font=ctk.CTkFont(size=12), wraplength=340)
        self.message.pack(pady=(12, 0))

    def _draw_pitch_lines(self, canvas: tk.Canvas) -> None:
        w = canvas.winfo_width() or 300
        h = canvas.winfo_height() or 100
        col = BORDER_BRIGHT
        # centre circle
        cx, cy, r = w // 2, h // 2, min(w, h) * 0.4
        canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=col, width=1)
        # centre line
        canvas.create_line(0, cy, w, cy, fill=col, width=1)
        canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill=col, outline="")

    def _field(self, parent, label: str, *, icon: str = "", show: str | None = None) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=f"{icon}  {label}" if icon else label,
                     text_color=self.theme.muted,
                     font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", pady=(0, 4))
        entry = ctk.CTkEntry(parent,
                             fg_color=CARD_ALT, border_color=BORDER_BRIGHT,
                             text_color=self.theme.text,
                             placeholder_text=label, show=show,
                             height=42, corner_radius=10, width=340)
        entry.pack(pady=(0, 14))
        return entry

    def login(self) -> None:
        self.message.configure(text="")
        user = storage.authenticate_user(self.username.get(), self.password.get())
        if not user:
            self.message.configure(text="⚠  Nom d'utilisateur ou mot de passe invalide.")
            return
        self.username.delete(0, "end")
        self.password.delete(0, "end")
        self.app.set_user(user)
        self.app.show_view("dashboard")


class RegisterView(BaseView):
    def __init__(self, parent, app: "ReservationApp") -> None:
        super().__init__(parent, app)

        shell = ctk.CTkFrame(self, fg_color="transparent")
        shell.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(shell, text="⚽  Créer un compte",
                     font=ctk.CTkFont(size=26, weight="bold"),
                     text_color=self.theme.text).pack(anchor="w", pady=(0, 4))
        ctk.CTkLabel(shell, text="Inscrivez-vous en tant que joueur pour commencer à réserver des terrains.",
                     font=ctk.CTkFont(size=12), text_color=self.theme.muted).pack(anchor="w", pady=(0, 22))

        self.username = self._field(shell, "Nom d'utilisateur",          icon="👤")
        self.password = self._field(shell, "Mot de passe",               icon="🔒", show="*")
        self.confirm  = self._field(shell, "Confirmer le mot de passe",  icon="🔒", show="*")

        ctk.CTkButton(shell, text="Créer un compte  →",
                      fg_color=ACCENT, hover_color=ACCENT_DARK,
                      text_color="#071009", height=44, corner_radius=12,
                      font=ctk.CTkFont(size=14, weight="bold"), width=340,
                      command=self.register).pack(pady=(6, 0))
        ctk.CTkButton(shell, text="← Retour à la connexion",
                      fg_color="transparent", hover_color=CARD_ALT,
                      text_color=self.theme.muted, height=36, corner_radius=12,
                      border_width=1, border_color=BORDER_BRIGHT, width=340,
                      command=lambda: self.app.show_view("login")).pack(pady=(10, 0))

        self.message = ctk.CTkLabel(shell, text="", text_color=DANGER,
                                    font=ctk.CTkFont(size=12), wraplength=340)
        self.message.pack(pady=(12, 0))

    def _field(self, parent, label: str, *, icon: str = "", show: str | None = None) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=f"{icon}  {label}" if icon else label,
                     text_color=self.theme.muted,
                     font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", pady=(0, 4))
        entry = ctk.CTkEntry(parent,
                             fg_color=CARD_ALT, border_color=BORDER_BRIGHT,
                             text_color=self.theme.text, placeholder_text=label,
                             show=show, height=42, corner_radius=10, width=340)
        entry.pack(pady=(0, 14))
        return entry

    def register(self) -> None:
        username = self.username.get().strip()
        password = self.password.get()
        confirm  = self.confirm.get()
        if not username or not password:
            self.message.configure(text="⚠  Le nom d'utilisateur et le mot de passe sont requis.")
            return
        if password != confirm:
            self.message.configure(text="⚠  Les mots de passe ne correspondent pas.")
            return
        try:
            storage.create_user(username, password, "player")
        except ValueError as exc:
            self.message.configure(text=f"⚠  {exc}")
            return
        self.username.delete(0, "end")
        self.password.delete(0, "end")
        self.confirm.delete(0, "end")
        self.app.flash("✓  Compte créé. Veuillez vous connecter.")
        self.app.show_view("login")


# ── Reservation dialog ────────────────────────────────────────────────────────

class ReservationDialog(ctk.CTkToplevel):
    def __init__(self, app: "ReservationApp", terrain: storage.TerrainRecord) -> None:
        super().__init__(app)
        self.app     = app
        self.theme   = app.theme
        self.terrain = terrain

        self.title(f"Réserver — {terrain.name}")
        self.geometry("600x500")
        self.configure(fg_color=APP_BG)
        self.transient(app)
        self.grab_set()
        self.resizable(False, False)

        card = Card(self, self.theme,
                    title=f"⚽  {terrain.name}",
                    subtitle=f"Prix par heure: {money(terrain.price_per_hour)}",
                    width=460, height=450)
        card.place(relx=0.5, rely=0.5, anchor="center")

        self.date_entry = self._field(card, "📅  Date", row=2, default=date.today().isoformat())
        self.time_entry = self._field(card, "🕕  Heure de début (HH:MM)", row=4, default="18:00")

        ctk.CTkLabel(card, text="⏱  Durée (heures)", text_color=self.theme.muted,
                     font=ctk.CTkFont(size=11, weight="bold")).grid(
            row=6, column=0, sticky="w", padx=22, pady=(12, 4))
        self.duration = ctk.CTkOptionMenu(
            card, values=["1", "2", "3", "4", "5"],
            fg_color=CARD_ALT, button_color=ACCENT, button_hover_color=ACCENT_DARK,
            text_color=self.theme.text, corner_radius=10)
        self.duration.set("2")
        self.duration.grid(row=7, column=0, sticky="ew", padx=22)

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.grid(row=8, column=0, sticky="ew", padx=22, pady=(18, 0))
        btn_row.grid_columnconfigure(0, weight=1)
        btn_row.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(btn_row, text="Confirmer la réservation",
                      fg_color=ACCENT, hover_color=ACCENT_DARK,
                      text_color="#071009", height=40, corner_radius=10,
                      font=ctk.CTkFont(size=13, weight="bold"),
                      command=self.confirm).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ctk.CTkButton(btn_row, text="Annuler",
                      fg_color="transparent", hover_color=CARD_HOVER,
                      text_color=self.theme.muted, height=40, corner_radius=10,
                      border_width=1, border_color=BORDER_BRIGHT,
                      command=self.destroy).grid(row=0, column=1, sticky="ew", padx=(6, 0))

        self.message = ctk.CTkLabel(card, text="", text_color=DANGER, wraplength=400,
                                    font=ctk.CTkFont(size=11))
        self.message.grid(row=9, column=0, sticky="w", padx=22, pady=(10, 0))

    def _field(self, parent, label: str, *, row: int, default: str = "") -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label, text_color=self.theme.muted,
                     font=ctk.CTkFont(size=11, weight="bold")).grid(
            row=row, column=0, sticky="w", padx=22, pady=(12, 4))
        entry = ctk.CTkEntry(parent, fg_color=CARD_ALT, border_color=BORDER_BRIGHT,
                             text_color=self.theme.text, height=40, corner_radius=10)
        entry.insert(0, default)
        entry.grid(row=row + 1, column=0, sticky="ew", padx=22)
        return entry

    def confirm(self) -> None:
        try:
            res = storage.create_reservation(
                user_id=self.app.current_user.id,
                terrain_id=self.terrain.id,
                res_date=self.date_entry.get().strip(),
                start_time=self.time_entry.get().strip(),
                duration=int(self.duration.get()),
            )
        except Exception as exc:
            self.message.configure(text=f"⚠  {exc}")
            return
        self.destroy()
        self.app.show_receipt(res.id)


# ── Receipt ───────────────────────────────────────────────────────────────────

class ReceiptView(BaseView):
    def __init__(self, parent, app: "ReservationApp") -> None:
        super().__init__(parent, app)

        self.card = Card(self, self.theme, title="✅  Réservation Confirmée",
                         subtitle="Votre réservation a été créée avec succès.",
                         width=580, height=600)
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.card.grid_rowconfigure(3, weight=1)

        Divider(self.card).grid(row=2, column=0, sticky="ew", padx=22, pady=(14, 0))

        self.body = ctk.CTkFrame(self.card, fg_color="transparent")
        self.body.grid(row=3, column=0, sticky="nsew", padx=22, pady=14)

        ctk.CTkButton(self.card, text="← Retour au tableau de bord",
                      fg_color=ACCENT, hover_color=ACCENT_DARK,
                      text_color="#071009", height=40, corner_radius=10,
                      font=ctk.CTkFont(size=13, weight="bold"),
                      command=lambda: self.app.show_view("dashboard")).grid(
            row=4, column=0, sticky="e", padx=22, pady=(0, 20))

    def set_reservation(self, res: storage.ReservationRecord) -> None:
        for child in self.body.winfo_children():
            child.destroy()

        status_map = {
            "Pending": "En attente",
            "Paid": "Payé",
            "Rejected": "Rejeté"
        }
        display_status = status_map.get(res.payment_status, res.payment_status)

        rows = [
            ("ID de réservation",  f"#{res.id}",               ACCENT2),
            ("Joueur",             res.username,                None),
            ("Terrain",            res.terrain_name,            None),
            ("Date",               safe_date(res.date),         None),
            ("Heure de début",     res.start_time,              None),
            ("Durée",              f"{res.duration} heure(s)",  None),
            ("Prix total",         money(res.total_price),      ACCENT2),
            ("Statut du paiement", display_status,              ACCENT if res.payment_status == "Paid" else ACCENT2),
            ("Créé le",            res.created_at,              None),
        ]
        for idx, (label, value, color) in enumerate(rows):
            ctk.CTkLabel(self.body, text=label, text_color=self.theme.muted,
                         font=ctk.CTkFont(size=11, weight="bold")).grid(
                row=idx, column=0, sticky="w", pady=(0, 8))
            ctk.CTkLabel(self.body, text=value,
                         text_color=color or self.theme.text,
                         font=ctk.CTkFont(size=13, weight="bold" if color else "normal")).grid(
                row=idx, column=1, sticky="w", padx=(20, 0), pady=(0, 8))
        self.body.grid_columnconfigure(1, weight=1)


# ── Dashboard ─────────────────────────────────────────────────────────────────

class DashboardView(BaseView):
    def __init__(self, parent, app: "ReservationApp") -> None:
        super().__init__(parent, app)
        self.configure(fg_color="transparent")
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.tabview: ctk.CTkTabview | None = None
        self.active_tab_name: str = "Vue d'ensemble"
        self._chart_canvases: list[FigureCanvasTkAgg] = []

        # ── Sidebar ──────────────────────────────────────────────────────────
        self.sidebar = Card(self, self.theme, width=230, height=900)
        self.sidebar.grid(row=0, column=0, sticky="nsw", padx=(14, 8), pady=14)
        self.sidebar.grid_rowconfigure(2, weight=1)  # nav fills space, user block at bottom

        # App branding top
        brand_frame = ctk.CTkFrame(self.sidebar, fg_color=CARD_ALT, corner_radius=14)
        brand_frame.grid(row=0, column=0, sticky="ew", padx=14, pady=(16, 0))
        ctk.CTkLabel(brand_frame, text="⚽  Gestionnaire de Terrains",
                     text_color=self.theme.text,
                     font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=14, pady=(10, 2))
        ctk.CTkLabel(brand_frame, text="Gestion des réservations",
                     text_color=self.theme.muted,
                     font=ctk.CTkFont(size=10)).pack(anchor="w", padx=14, pady=(0, 10))

        # Section label + nav
        ctk.CTkLabel(self.sidebar, text="NAVIGATION",
                     text_color=TEXT_SECONDARY,
                     font=ctk.CTkFont(size=10, weight="bold")).grid(
            row=1, column=0, sticky="w", padx=18, pady=(16, 4))

        self.menu_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.menu_frame.grid(row=2, column=0, sticky="new", padx=14)
        self.menu_frame.grid_columnconfigure(0, weight=1)

        # ── Bottom user block ─────────────────────────────────────────────────
        bottom = ctk.CTkFrame(self.sidebar, fg_color=CARD_ALT, corner_radius=14)
        bottom.grid(row=3, column=0, sticky="sew", padx=14, pady=(0, 14))
        bottom.grid_columnconfigure(0, weight=1)

        # live indicator + username
        top_row = ctk.CTkFrame(bottom, fg_color="transparent")
        top_row.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 0))
        ctk.CTkLabel(top_row, text="● LIVE",
                     text_color=ACCENT,
                     font=ctk.CTkFont(size=10, weight="bold")).pack(side="left")

        self.user_label = ctk.CTkLabel(bottom, text="",
                                       text_color=self.theme.text,
                                       font=ctk.CTkFont(size=14, weight="bold"),
                                       wraplength=185, justify="left")
        self.user_label.grid(row=1, column=0, sticky="w", padx=12, pady=(6, 0))

        self.role_label = ctk.CTkLabel(bottom, text="",
                                       text_color=self.theme.muted,
                                       font=ctk.CTkFont(size=10))
        self.role_label.grid(row=2, column=0, sticky="w", padx=12, pady=(2, 10))

        Divider(bottom).grid(row=3, column=0, sticky="ew", padx=10, pady=(0, 10))

        ctk.CTkButton(bottom, text="↺  Actualiser",
                      fg_color=ACCENT, hover_color=ACCENT_DARK,
                      text_color="#071009", height=34, corner_radius=10,
                      font=ctk.CTkFont(size=12, weight="bold"),
                      command=self.refresh).grid(row=4, column=0, sticky="ew", padx=12, pady=(0, 6))
        ctk.CTkButton(bottom, text="Se déconnecter",
                      fg_color="transparent", hover_color=CARD_HOVER,
                      text_color=self.theme.muted, height=34, corner_radius=10,
                      border_width=1, border_color=BORDER_BRIGHT,
                      font=ctk.CTkFont(size=12),
                      command=self.app.logout).grid(row=5, column=0, sticky="ew", padx=12, pady=(0, 12))

        self.notice = ctk.CTkLabel(self.sidebar, text="", text_color=self.theme.muted,
                                   wraplength=195, justify="left", font=ctk.CTkFont(size=10))
        self.notice.grid(row=4, column=0, sticky="w", padx=16, pady=(2, 0))

        # ── Content panel ─────────────────────────────────────────────────────
        self.content = Card(self, self.theme, width=1100, height=900)
        self.content.grid(row=0, column=1, sticky="nsew", padx=(8, 14), pady=14)
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(4, weight=1)

        self.hero = ctk.CTkFrame(self.content, fg_color="transparent")
        self.hero.grid(row=2, column=0, sticky="ew", padx=18, pady=(10, 6))
        self.hero.grid_columnconfigure(0, weight=1)

        self.top_stats = ctk.CTkFrame(self.content, fg_color="transparent")
        self.top_stats.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 8))
        for col in range(4):
            self.top_stats.grid_columnconfigure(col, weight=1)

        self.body = ctk.CTkFrame(self.content, fg_color="transparent")
        self.body.grid(row=4, column=0, sticky="nsew", padx=18, pady=(0, 14))

        self._build_menu()

    # ── Sidebar nav ───────────────────────────────────────────────────────────

    def set_user(self, user: storage.UserRecord) -> None:
        self.user_label.configure(text=user.username)
        self.role_label.configure(text=f"Role: {user.role}")
        self._build_menu()

    def _build_menu(self) -> None:
        for child in self.menu_frame.winfo_children():
            child.destroy()
        user = self.app.current_user
        if user is None:
            return
        icons = {"Vue d'ensemble": "▦", "Terrains": "🏟", "Réservations": "📋",
                 "Joueurs": "👥", "Admin": "⚙", "Stats": "📊"}
        sections = ["Vue d'ensemble", "Terrains", "Réservations", "Stats"]
        if user.role == "admin":
            sections = ["Vue d'ensemble", "Terrains", "Réservations", "Joueurs", "Admin", "Stats"]
        for row, section in enumerate(sections):
            active = section == self.active_tab_name
            icon   = icons.get(section, "›")
            ctk.CTkButton(
                self.menu_frame,
                text=f"  {icon}  {section}",
                anchor="w",
                fg_color=ACCENT if active else "transparent",
                hover_color=CARD_HOVER if not active else ACCENT_DARK,
                text_color="#071009" if active else self.theme.text,
                border_width=0,
                corner_radius=10, height=38,
                font=ctk.CTkFont(size=12, weight="bold" if active else "normal"),
                command=lambda name=section: self.activate_tab(name),
            ).grid(row=row, column=0, sticky="ew", pady=2)

    def activate_tab(self, name: str) -> None:
        self.active_tab_name = name
        if self.tabview is not None:
            try:
                self.tabview.set(name)
            except Exception:
                pass
        self._build_menu()

    # ── Refresh ───────────────────────────────────────────────────────────────

    def refresh(self) -> None:
        if self.app.current_user is None:
            return
        self._chart_canvases.clear()
        for frame in (self.top_stats, self.body, self.hero):
            for child in frame.winfo_children():
                child.destroy()
        if self.app.current_user.role == "admin":
            self._render_admin()
        else:
            self._render_player()
        self.activate_tab(self.active_tab_name or "Vue d'ensemble")

    # ── Hero banner ───────────────────────────────────────────────────────────

    def _render_hero(self, *, title: str, subtitle: str, badge: str = "") -> None:
        panel = ctk.CTkFrame(self.hero, fg_color=CARD_ALT, corner_radius=14,
                             border_width=1, border_color=BORDER_BRIGHT)
        panel.pack(fill="x")
        panel.grid_columnconfigure(0, weight=1)

        inner = ctk.CTkFrame(panel, fg_color="transparent")
        inner.grid(row=0, column=0, sticky="ew", padx=18, pady=14)

        if badge:
            ctk.CTkLabel(inner, text=badge,
                         fg_color=ACCENT_DARK, text_color=LINE_WHITE,
                         corner_radius=6, font=ctk.CTkFont(size=10, weight="bold"),
                         width=80, height=20).pack(anchor="w", pady=(0, 6))

        ctk.CTkLabel(inner, text=title, text_color=self.theme.text,
                     font=ctk.CTkFont(size=18, weight="bold"), justify="left").pack(anchor="w")
        ctk.CTkLabel(inner, text=subtitle, text_color=self.theme.muted,
                     font=ctk.CTkFont(size=11), justify="left", wraplength=800).pack(anchor="w", pady=(4, 0))

    # ── Stat cards ────────────────────────────────────────────────────────────

    def _stat_card(self, parent, title: str, value: str, accent: str | None = None, icon: str = "") -> None:
        card = ctk.CTkFrame(parent, fg_color=CARD_ALT, corner_radius=14,
                            border_width=1, border_color=BORDER_BRIGHT)
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(card, text=f"{icon}  {title}" if icon else title,
                     text_color=self.theme.muted,
                     font=ctk.CTkFont(size=11)).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 2))
        ctk.CTkLabel(card, text=value,
                     text_color=accent or self.theme.text,
                     font=ctk.CTkFont(size=22, weight="bold")).grid(row=1, column=0, sticky="w", padx=14, pady=(0, 12))
        card.pack(side="left", expand=True, fill="x", padx=4)

    # ── Chart helpers ─────────────────────────────────────────────────────────

    def _chart_card(self, parent, title: str, subtitle: str = "") -> ctk.CTkFrame:
        card = ctk.CTkFrame(parent, fg_color=CARD_ALT, corner_radius=14,
                            border_width=1, border_color=BORDER_BRIGHT)
        ctk.CTkLabel(card, text=title, text_color=self.theme.text,
                     font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=14, pady=(10, 1))
        if subtitle:
            ctk.CTkLabel(card, text=subtitle, text_color=self.theme.muted,
                         font=ctk.CTkFont(size=10)).pack(anchor="w", padx=14, pady=(0, 6))
        return card

    def _embed_bar_chart(self, parent, labels: list[str], values: list[float],
                         *, color: str, ylabel: str) -> None:
        fig = Figure(figsize=(4.6, 2.4), dpi=96)
        ax  = fig.add_subplot(111)
        ax.set_facecolor(CHART_BG)
        fig.patch.set_facecolor(CHART_BG)
        bars = ax.bar(labels, values, color=color, width=0.5, zorder=3)
        # subtle rounded top highlight
        for bar in bars:
            bar.set_linewidth(0)
        ax.tick_params(axis="x", labelrotation=15, labelsize=8, colors=TEXT_SECONDARY)
        ax.tick_params(axis="y", labelsize=8, colors=TEXT_SECONDARY)
        ax.set_ylabel(ylabel, color=TEXT_SECONDARY, fontsize=8)
        ax.grid(axis="y", alpha=0.12, color=BORDER_BRIGHT, zorder=0)
        for spine in ax.spines.values():
            spine.set_color(BORDER)
        fig.tight_layout(pad=1.2)

        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=(0, 10))
        self._chart_canvases.append(canvas)

    # ── Player view ───────────────────────────────────────────────────────────

    def _render_player(self) -> None:
        terrains     = storage.list_terrains()
        reservations = storage.list_reservations_for_user(self.app.current_user.id)
        stats        = storage.get_player_stats(self.app.current_user.id)

        self._stat_card(self.top_stats, "Terrains",       str(len(terrains)),      ACCENT,  "🏟")
        self._stat_card(self.top_stats, "Réservations",   str(len(reservations)),  "#7dd3fc","📋")
        self._stat_card(self.top_stats, "Total dépensé",  money(sum(r.total_price for r in reservations)), ACCENT2, "💰")
        self._stat_card(self.top_stats, "Mois suivis",    str(len(stats["months"])), "#c4b5fd","📅")

        tab = ctk.CTkTabview(self.body, fg_color=CARD_BG,
                             segmented_button_fg_color=CARD_ALT)
        tab.pack(fill="both", expand=True)
        for name in ("Vue d'ensemble", "Terrains", "Réservations", "Stats"):
            tab.add(name)
        tab._segmented_button.grid_forget()
        self.tabview = tab

        self._render_hero(
            title=f"Bon retour, {self.app.current_user.username} 👋",
            subtitle="Gérez vos réservations, consultez vos dépenses et réservez un terrain.",
            badge="JOUEUR",
        )

        # ── Overview tab ──────────────────────────────────────────────────────
        ov = ctk.CTkFrame(tab.tab("Overview"), fg_color="transparent")
        ov.pack(fill="both", expand=True, padx=6, pady=6)
        ov.grid_columnconfigure(0, weight=1)
        ov.grid_rowconfigure(1, weight=1)

        top_row = ctk.CTkFrame(ov, fg_color="transparent")
        top_row.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        top_row.grid_columnconfigure(0, weight=1)
        top_row.grid_columnconfigure(1, weight=1)

        act = ctk.CTkFrame(top_row, fg_color=CARD_ALT, corner_radius=12,
                           border_width=1, border_color=BORDER_BRIGHT)
        act.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        ctk.CTkLabel(act, text="🏟  Terrain Activity", text_color=self.theme.text,
                     font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=12, pady=(10, 4))
        for name, count in zip(stats.get("terrain_names", []), stats.get("terrain_counts", [])):
            row_f = ctk.CTkFrame(act, fg_color="transparent")
            row_f.pack(fill="x", padx=12, pady=2)
            ctk.CTkLabel(row_f, text=name, text_color=self.theme.muted,
                         font=ctk.CTkFont(size=11)).pack(side="left")
            ctk.CTkLabel(row_f, text=str(count), text_color=ACCENT,
                         font=ctk.CTkFont(size=11, weight="bold")).pack(side="right")
        act.pack_configure() if not stats.get("terrain_names") else None

        rec = ctk.CTkFrame(top_row, fg_color=CARD_ALT, corner_radius=12,
                           border_width=1, border_color=BORDER_BRIGHT)
        rec.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        ctk.CTkLabel(rec, text="📋  Recent Reservations", text_color=self.theme.text,
                     font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=12, pady=(10, 4))
        if reservations:
            for res in reservations[:4]:
                r_frame = ctk.CTkFrame(rec, fg_color="transparent")
                r_frame.pack(fill="x", padx=12, pady=2)
                ctk.CTkLabel(r_frame, text=res.terrain_name, text_color=self.theme.muted,
                             font=ctk.CTkFont(size=11)).pack(side="left")
                ctk.CTkLabel(r_frame, text=money(res.total_price), text_color=ACCENT2,
                             font=ctk.CTkFont(size=11, weight="bold")).pack(side="right")
        else:
            ctk.CTkLabel(rec, text="No reservations yet.", text_color=self.theme.muted,
                         font=ctk.CTkFont(size=11)).pack(anchor="w", padx=12, pady=(0, 10))

        charts_frame = ctk.CTkFrame(ov, fg_color="transparent")
        charts_frame.grid(row=1, column=0, sticky="nsew")
        self._player_charts(charts_frame, stats)

        # ── Terrains tab ──────────────────────────────────────────────────────
        tlist = ctk.CTkScrollableFrame(tab.tab("Terrains"), fg_color="transparent",
                                       scrollbar_button_color=BORDER_BRIGHT)
        tlist.pack(fill="both", expand=True, padx=6, pady=6)
        for terrain in terrains:
            self._terrain_row_player(tlist, terrain)

        # ── Reservations tab ──────────────────────────────────────────────────
        rlist = ctk.CTkScrollableFrame(tab.tab("Reservations"), fg_color="transparent",
                                       scrollbar_button_color=BORDER_BRIGHT)
        rlist.pack(fill="both", expand=True, padx=6, pady=6)
        if reservations:
            for res in reservations:
                self._reservation_row(rlist, res, player_mode=True)
        else:
            ctk.CTkLabel(rlist, text="No reservations yet.", text_color=self.theme.muted).pack(pady=20)

        # ── Stats tab ─────────────────────────────────────────────────────────
        sf = ctk.CTkFrame(tab.tab("Stats"), fg_color="transparent")
        sf.pack(fill="both", expand=True, padx=6, pady=6)
        self._simple_stats(sf, stats)
        self._player_charts(sf, stats)

    # ── Admin view ────────────────────────────────────────────────────────────

    def _render_admin(self) -> None:
        terrains     = storage.list_terrains()
        reservations = storage.list_all_reservations()
        players      = storage.list_players_with_stats()
        stats        = storage.get_admin_stats()
        revenue      = sum(stats["terrain_revenues"])

        self._stat_card(self.top_stats, "Terrains",     str(len(terrains)),     ACCENT,  "🏟")
        self._stat_card(self.top_stats, "Reservations", str(len(reservations)), "#7dd3fc","📋")
        self._stat_card(self.top_stats, "Players",      str(len(players)),      "#86efac","👥")
        self._stat_card(self.top_stats, "Revenue",      money(revenue),         ACCENT2, "💰")

        tab = ctk.CTkTabview(self.body, fg_color=CARD_BG,
                             segmented_button_fg_color=CARD_ALT)
        tab.pack(fill="both", expand=True)
        for name in ("Overview", "Terrains", "Reservations", "Players", "Admin", "Stats"):
            tab.add(name)
        tab._segmented_button.grid_forget()
        self.tabview = tab

        self._render_hero(
            title="Admin Dashboard  —  Stadium Overview",
            subtitle="Monitor revenue, manage terrains, view all reservations and player activity.",
            badge="ADMIN",
        )

        # ── Overview tab ──────────────────────────────────────────────────────
        ov = ctk.CTkFrame(tab.tab("Overview"), fg_color="transparent")
        ov.pack(fill="both", expand=True, padx=6, pady=6)
        ov.grid_columnconfigure(0, weight=1)
        ov.grid_rowconfigure(0, weight=1)
        self._admin_charts(ov, stats)

        # ── Terrains tab ──────────────────────────────────────────────────────
        ttab = ctk.CTkScrollableFrame(tab.tab("Terrains"), fg_color="transparent",
                                      scrollbar_button_color=BORDER_BRIGHT)
        ttab.pack(fill="both", expand=True, padx=6, pady=6)
        self._terrain_form(ttab)
        for terrain in terrains:
            self._terrain_row_admin(ttab, terrain)

        # ── Reservations tab ──────────────────────────────────────────────────
        rt_frame = ctk.CTkFrame(tab.tab("Reservations"), fg_color="transparent")
        rt_frame.pack(fill="x", padx=10, pady=(10, 5))
        ctk.CTkLabel(rt_frame, text="All Bookings", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        ctk.CTkButton(rt_frame, text="📥  Export CSV", width=120, height=32,
                      fg_color=ACCENT, hover_color=ACCENT_DARK, text_color="#071009",
                      font=ctk.CTkFont(size=11, weight="bold"),
                      command=self._export_reservations).pack(side="right")

        rtab = ctk.CTkScrollableFrame(tab.tab("Reservations"), fg_color="transparent",
                                      scrollbar_button_color=BORDER_BRIGHT)
        rtab.pack(fill="both", expand=True, padx=6, pady=6)
        for res in reservations:
            self._reservation_row(rtab, res, player_mode=False)

        # ── Players tab ───────────────────────────────────────────────────────
        pt_frame = ctk.CTkFrame(tab.tab("Players"), fg_color="transparent")
        pt_frame.pack(fill="x", padx=10, pady=(10, 5))
        ctk.CTkLabel(pt_frame, text="Registered Players", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left")
        ctk.CTkButton(pt_frame, text="📥  Export CSV", width=120, height=32,
                      fg_color=ACCENT, hover_color=ACCENT_DARK, text_color="#071009",
                      font=ctk.CTkFont(size=11, weight="bold"),
                      command=self._export_players).pack(side="right")

        ptab = ctk.CTkScrollableFrame(tab.tab("Players"), fg_color="transparent",
                                      scrollbar_button_color=BORDER_BRIGHT)
        ptab.pack(fill="both", expand=True, padx=6, pady=6)
        for item in players:
            self._player_row(ptab, item)

        # ── Admin tab ─────────────────────────────────────────────────────────
        atab = ctk.CTkScrollableFrame(tab.tab("Admin"), fg_color="transparent",
                                      scrollbar_button_color=BORDER_BRIGHT)
        atab.pack(fill="both", expand=True, padx=6, pady=6)
        self._admin_form(atab)

        # ── Stats tab ─────────────────────────────────────────────────────────
        stab = ctk.CTkFrame(tab.tab("Stats"), fg_color="transparent")
        stab.pack(fill="both", expand=True, padx=6, pady=6)
        self._simple_stats(stab, stats)
        self._admin_charts(stab, stats)

    # ── Form builders ─────────────────────────────────────────────────────────

    def _terrain_form(self, parent) -> None:
        card = ctk.CTkFrame(parent, fg_color=CARD_ALT, corner_radius=14,
                            border_width=1, border_color=BORDER_BRIGHT)
        card.pack(fill="x", padx=4, pady=(0, 10))
        for col in range(3):
            card.grid_columnconfigure(col, weight=1)
        ctk.CTkLabel(card, text="➕  Add New Terrain", text_color=self.theme.text,
                     font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", padx=14, pady=(12, 6))
        name  = ctk.CTkEntry(card, placeholder_text="Terrain name",
                             fg_color=CARD_BG, border_color=BORDER_BRIGHT,
                             text_color=self.theme.text, height=38, corner_radius=10)
        price = ctk.CTkEntry(card, placeholder_text="Price / hour",
                             fg_color=CARD_BG, border_color=BORDER_BRIGHT,
                             text_color=self.theme.text, height=38, corner_radius=10)
        name.grid (row=1, column=0, sticky="ew", padx=(14, 6), pady=(0, 12))
        price.grid(row=1, column=1, sticky="ew", padx=6,       pady=(0, 12))
        ctk.CTkButton(card, text="Add Terrain",
                      fg_color=ACCENT, hover_color=ACCENT_DARK,
                      text_color="#071009", height=38, corner_radius=10,
                      font=ctk.CTkFont(size=12, weight="bold"),
                      command=lambda: self._add_terrain(name, price)).grid(
            row=1, column=2, sticky="ew", padx=(6, 14), pady=(0, 12))

    def _admin_form(self, parent) -> None:
        card = ctk.CTkFrame(parent, fg_color=CARD_ALT, corner_radius=14,
                            border_width=1, border_color=BORDER_BRIGHT)
        card.pack(fill="x", padx=4, pady=(0, 10))
        for col in range(3):
            card.grid_columnconfigure(col, weight=1)
        ctk.CTkLabel(card, text="⚙  Create Admin Account", text_color=self.theme.text,
                     font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", padx=14, pady=(12, 6))
        username = ctk.CTkEntry(card, placeholder_text="Username",
                                fg_color=CARD_BG, border_color=BORDER_BRIGHT,
                                text_color=self.theme.text, height=38, corner_radius=10)
        password = ctk.CTkEntry(card, placeholder_text="Password", show="*",
                                fg_color=CARD_BG, border_color=BORDER_BRIGHT,
                                text_color=self.theme.text, height=38, corner_radius=10)
        username.grid(row=1, column=0, sticky="ew", padx=(14, 6), pady=(0, 12))
        password.grid(row=1, column=1, sticky="ew", padx=6,       pady=(0, 12))
        ctk.CTkButton(card, text="Create",
                      fg_color=ACCENT2, hover_color=ACCENT2_HOVER,
                      text_color="#071009", height=38, corner_radius=10,
                      font=ctk.CTkFont(size=12, weight="bold"),
                      command=lambda: self._add_admin(username, password)).grid(
            row=1, column=2, sticky="ew", padx=(6, 14), pady=(0, 12))

        admins_label = ctk.CTkLabel(parent, text="Current Admins",
                                    text_color=self.theme.muted,
                                    font=ctk.CTkFont(size=11, weight="bold"))
        admins_label.pack(anchor="w", padx=8, pady=(4, 4))
        for admin in storage.list_admins():
            line = ctk.CTkFrame(parent, fg_color=CARD_ALT, corner_radius=10,
                                border_width=1, border_color=BORDER)
            line.pack(fill="x", padx=4, pady=3)
            ctk.CTkLabel(line, text=f"⚙  {admin.username}",
                         text_color=self.theme.text,
                         font=ctk.CTkFont(size=12)).pack(side="left", padx=14, pady=8)

    # ── Stats helpers ─────────────────────────────────────────────────────────

    def _simple_stats(self, parent, stats: dict) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=(0, 6))
        row.grid_columnconfigure(0, weight=1)
        row.grid_columnconfigure(1, weight=1)

        left  = ctk.CTkFrame(row, fg_color=CARD_ALT, corner_radius=12,
                             border_width=1, border_color=BORDER_BRIGHT)
        right = ctk.CTkFrame(row, fg_color=CARD_ALT, corner_radius=12,
                             border_width=1, border_color=BORDER_BRIGHT)
        left.grid (row=0, column=0, sticky="nsew", padx=(0, 4))
        right.grid(row=0, column=1, sticky="nsew", padx=(4, 0))

        ctk.CTkLabel(left, text="🏟  Terrain Activity", text_color=self.theme.text,
                     font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=12, pady=(8, 4))
        for name, count in zip(stats.get("terrain_names", []), stats.get("terrain_counts", [])):
            f = ctk.CTkFrame(left, fg_color="transparent")
            f.pack(fill="x", padx=12, pady=1)
            ctk.CTkLabel(f, text=name, text_color=self.theme.muted,
                         font=ctk.CTkFont(size=11)).pack(side="left")
            ctk.CTkLabel(f, text=str(count), text_color=ACCENT,
                         font=ctk.CTkFont(size=11, weight="bold")).pack(side="right")

        ctk.CTkLabel(right, text="📅  Monthly Spending", text_color=self.theme.text,
                     font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=12, pady=(8, 4))
        months   = stats.get("months", [])
        spending = stats.get("spending", [])
        if months:
            for month, amount in zip(months, spending):
                f = ctk.CTkFrame(right, fg_color="transparent")
                f.pack(fill="x", padx=12, pady=1)
                ctk.CTkLabel(f, text=month, text_color=self.theme.muted,
                             font=ctk.CTkFont(size=11)).pack(side="left")
                ctk.CTkLabel(f, text=money(amount), text_color=ACCENT2,
                             font=ctk.CTkFont(size=11, weight="bold")).pack(side="right")
        else:
            ctk.CTkLabel(right, text="No spending data yet.", text_color=self.theme.muted,
                         font=ctk.CTkFont(size=11)).pack(anchor="w", padx=12, pady=6)

    def _player_charts(self, parent, stats: dict) -> None:
        charts = ctk.CTkFrame(parent, fg_color="transparent")
        charts.pack(fill="both", expand=True, pady=(4, 0))
        charts.grid_columnconfigure(0, weight=1)
        charts.grid_columnconfigure(1, weight=1)

        left  = self._chart_card(charts, "📊  Reservations by Terrain", "Bookings per pitch")
        right = self._chart_card(charts, "💰  Monthly Spending",          "Last recorded months")
        left.grid (row=0, column=0, sticky="nsew", padx=(0, 4), pady=0)
        right.grid(row=0, column=1, sticky="nsew", padx=(4, 0), pady=0)

        self._embed_bar_chart(left,  stats.get("terrain_names", []),
                              [float(v) for v in stats.get("terrain_counts", [])],
                              color=ACCENT, ylabel="Reservations")
        self._embed_bar_chart(right, stats.get("months", []),
                              [float(v) for v in stats.get("spending", [])],
                              color=ACCENT2, ylabel="TND")

    def _admin_charts(self, parent, stats: dict) -> None:
        charts = ctk.CTkFrame(parent, fg_color="transparent")
        charts.pack(fill="both", expand=True, pady=(4, 0))
        charts.grid_columnconfigure(0, weight=1)
        charts.grid_columnconfigure(1, weight=1)
        charts.grid_rowconfigure(0, weight=2)
        charts.grid_rowconfigure(1, weight=1)

        left   = self._chart_card(charts, "📊  Reservations / Terrain", "Total bookings per pitch")
        right  = self._chart_card(charts, "💰  Revenue / Terrain",       "Revenue per pitch (TND)")
        bottom = self._chart_card(charts, "👥  Top Players",              "Most active by bookings")
        left.grid  (row=0, column=0, sticky="nsew", padx=(0, 4), pady=(0, 4))
        right.grid (row=0, column=1, sticky="nsew", padx=(4, 0), pady=(0, 4))
        bottom.grid(row=1, column=0, columnspan=2,  sticky="nsew")

        self._embed_bar_chart(left,   stats.get("terrain_names", []),
                              [float(v) for v in stats.get("terrain_counts", [])],
                              color=ACCENT,  ylabel="Bookings")
        self._embed_bar_chart(right,  stats.get("terrain_names", []),
                              [float(v) for v in stats.get("terrain_revenues", [])],
                              color=ACCENT2, ylabel="TND")
        self._embed_bar_chart(bottom, stats.get("player_names", []),
                              [float(v) for v in stats.get("player_counts", [])],
                              color="#86efac", ylabel="Bookings")

    # ── Row helpers ───────────────────────────────────────────────────────────

    def _terrain_row_player(self, parent, terrain) -> None:
        row = ctk.CTkFrame(parent, fg_color=CARD_ALT, corner_radius=12,
                           border_width=1, border_color=BORDER_BRIGHT)
        row.pack(fill="x", padx=4, pady=5)
        row.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(row, text=f"🏟  {terrain.name}",
                     text_color=self.theme.text,
                     font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=14, pady=(12, 2))
        ctk.CTkLabel(row, text=f"{money(terrain.price_per_hour)} / hour",
                     text_color=ACCENT2,
                     font=ctk.CTkFont(size=11)).grid(
            row=1, column=0, sticky="w", padx=14, pady=(0, 12))
        ctk.CTkButton(row, text="Book Now",
                      width=120, height=36,
                      fg_color=ACCENT, hover_color=ACCENT_DARK,
                      text_color="#071009", corner_radius=10,
                      font=ctk.CTkFont(size=12, weight="bold"),
                      command=lambda t=terrain: self.app.open_reservation(t)).grid(
            row=0, column=1, rowspan=2, sticky="e", padx=14, pady=12)

    def _terrain_row_admin(self, parent, terrain) -> None:
        row = ctk.CTkFrame(parent, fg_color=CARD_ALT, corner_radius=12,
                           border_width=1, border_color=BORDER_BRIGHT)
        row.pack(fill="x", padx=4, pady=5)
        row.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(row, text=f"🏟  {terrain.name}",
                     text_color=self.theme.text,
                     font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=14, pady=(10, 2))
        ctk.CTkLabel(row, text=f"{money(terrain.price_per_hour)} / hour",
                     text_color=ACCENT2, font=ctk.CTkFont(size=11)).grid(
            row=1, column=0, sticky="w", padx=14, pady=(0, 10))

    def _reservation_row(self, parent, res: storage.ReservationRecord, *, player_mode: bool) -> None:
        row = ctk.CTkFrame(parent, fg_color=CARD_ALT, corner_radius=12,
                           border_width=1, border_color=BORDER_BRIGHT)
        row.pack(fill="x", padx=4, pady=4)
        row.grid_columnconfigure(0, weight=1)

        line1 = f"🏟  {res.terrain_name}   •   {safe_date(res.date)}  {res.start_time}   •   {res.duration}h"
        line2 = f"{money(res.total_price)}   •   {res.payment_status}"
        if not player_mode:
            line1 = f"👤 {res.username}   |   " + line1

        status_color = ACCENT2
        if res.payment_status == "Paid":
            status_color = ACCENT
        elif res.payment_status == "Rejected":
            status_color = DANGER

        ctk.CTkLabel(row, text=line1, text_color=self.theme.text,
                     font=ctk.CTkFont(size=12), justify="left").grid(
            row=0, column=0, sticky="w", padx=14, pady=(10, 2))
        ctk.CTkLabel(row, text=line2,
                     text_color=status_color,
                     font=ctk.CTkFont(size=11), justify="left").grid(
            row=1, column=0, sticky="w", padx=14, pady=(0, 10))

        if not player_mode and res.payment_status == "Pending":
            btn_frame = ctk.CTkFrame(row, fg_color="transparent")
            btn_frame.grid(row=0, column=1, rowspan=2, sticky="e", padx=14, pady=10)

            ctk.CTkButton(btn_frame, text="Mark Paid", width=80,
                          fg_color=ACCENT, hover_color=ACCENT_DARK,
                          text_color="#071009", height=32, corner_radius=8,
                          font=ctk.CTkFont(size=11, weight="bold"),
                          command=lambda rid=res.id: self._mark_paid(rid)).pack(side="left", padx=(0, 6))

            ctk.CTkButton(btn_frame, text="Reject", width=80,
                          fg_color="transparent", hover_color="#3d1212",
                          text_color=DANGER, height=32, corner_radius=8,
                          border_width=1, border_color=DANGER,
                          font=ctk.CTkFont(size=11),
                          command=lambda rid=res.id: self._mark_rejected(rid)).pack(side="left")

    def _player_row(self, parent, item: dict) -> None:
        row = ctk.CTkFrame(parent, fg_color=CARD_ALT, corner_radius=12,
                           border_width=1, border_color=BORDER_BRIGHT)
        row.pack(fill="x", padx=4, pady=4)
        row.grid_columnconfigure(0, weight=1)
        user = item["user"]
        ctk.CTkLabel(row, text=f"👤  {user.username}",
                     text_color=self.theme.text,
                     font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=14, pady=(10, 2))
        ctk.CTkLabel(row, text=f"{item['res_count']} booking(s)   •   {money(item['total_spent'])}",
                     text_color=self.theme.muted, font=ctk.CTkFont(size=11)).grid(
            row=1, column=0, sticky="w", padx=14, pady=(0, 10))
        ctk.CTkButton(row, text="Delete", width=90,
                      fg_color="transparent", hover_color="#3d1212",
                      text_color=DANGER, height=34, corner_radius=8,
                      border_width=1, border_color=DANGER,
                      font=ctk.CTkFont(size=11),
                      command=lambda uid=user.id: self._delete_player(uid)).grid(
            row=0, column=1, rowspan=2, sticky="e", padx=14, pady=10)

    # ── Actions ───────────────────────────────────────────────────────────────

    def _add_terrain(self, name_entry: ctk.CTkEntry, price_entry: ctk.CTkEntry) -> None:
        try:
            storage.add_terrain(name_entry.get(), float(price_entry.get()))
        except Exception as exc:
            self.app.flash(f"⚠  {exc}"); return
        name_entry.delete(0, "end")
        price_entry.delete(0, "end")
        self.app.flash("✓  Terrain added.")
        self.refresh()

    def _add_admin(self, username: ctk.CTkEntry, password: ctk.CTkEntry) -> None:
        try:
            storage.create_user(username.get(), password.get(), "admin")
        except Exception as exc:
            self.app.flash(f"⚠  {exc}"); return
        username.delete(0, "end")
        password.delete(0, "end")
        self.app.flash("✓  Administrator created.")
        self.refresh()

    def _mark_paid(self, reservation_id: int) -> None:
        storage.mark_reservation_paid(reservation_id)
        self.app.flash(f"✓  Reservation #{reservation_id} marked as paid.")
        self.refresh()

    def _mark_rejected(self, reservation_id: int) -> None:
        storage.mark_reservation_rejected(reservation_id)
        self.app.flash(f"✗  Reservation #{reservation_id} rejected.")
        self.refresh()

    def _export_reservations(self) -> None:
        reservations = storage.list_all_reservations()
        if not reservations:
            self.app.flash("No reservations to export.")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            initialfile=f"reservations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        if not path:
            return

        try:
            with open(path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["ID", "Player", "Terrain", "Date", "Time", "Duration", "Price", "Status", "Created At"])
                for r in reservations:
                    writer.writerow([r.id, r.username, r.terrain_name, r.date, r.start_time, r.duration, r.total_price, r.payment_status, r.created_at])
            self.app.flash(f"✓  Reservations exported to {Path(path).name}")
        except Exception as e:
            self.app.flash(f"Error exporting: {e}")

    def _export_players(self) -> None:
        players = storage.list_players_with_stats()
        if not players:
            self.app.flash("No players to export.")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            initialfile=f"players_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        if not path:
            return

        try:
            with open(path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["ID", "Username", "Bookings", "Total Spent"])
                for item in players:
                    u = item["user"]
                    writer.writerow([u.id, u.username, item["res_count"], item["total_spent"]])
            self.app.flash(f"✓  Players exported to {Path(path).name}")
        except Exception as e:
            self.app.flash(f"Error exporting: {e}")

    def _delete_player(self, user_id: int) -> None:
        storage.delete_player(user_id)
        self.app.flash("✓  Player deleted.")
        self.refresh()


# ── Application root ──────────────────────────────────────────────────────────

class ReservationApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        storage.initialize_database()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.theme = Theme()
        self.current_user: Optional[storage.UserRecord] = None
        self.current_reservation: Optional[storage.ReservationRecord] = None

        self.title("Terrain Manager — Gestion de réservation")
        self.geometry("1440x920")
        self.minsize(1180, 760)
        self.configure(fg_color=APP_BG)

        self._bg_photo      = None
        self._bg_size       = (0, 0)
        self._bg_render_job = None
        self._bg_source     = self._load_background_source()

        # Background canvas
        self.background = tk.Canvas(self, highlightthickness=0, bd=0, bg=APP_BG)
        self.background.place(relx=0, rely=0, relwidth=1, relheight=1)
        self._bg_image_id = self.background.create_image(0, 0, anchor="nw")
        self._bg_tint_id  = self.background.create_rectangle(
            0, 0, 1, 1, fill="#050e07", outline="", stipple="gray50")

        # UI overlay
        self.overlay = ctk.CTkFrame(self, fg_color="transparent")
        self.overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.overlay.lift()

        # Top banner
        self.banner = ctk.CTkFrame(self.overlay, fg_color=CARD_BG, corner_radius=0, height=50,
                                   border_width=0)
        self.banner.pack(fill="x", side="top")
        self.banner.pack_propagate(False)

        ctk.CTkLabel(self.banner, text="⚽",
                     font=ctk.CTkFont(size=20)).pack(side="left", padx=(16, 4))
        ctk.CTkLabel(self.banner, text="Terrain Manager",
                     text_color=TEXT_PRIMARY,
                     font=ctk.CTkFont(size=15, weight="bold")).pack(side="left", padx=(0, 4))
        ctk.CTkLabel(self.banner, text="— Gestion de réservation",
                     text_color=TEXT_SECONDARY,
                     font=ctk.CTkFont(size=12)).pack(side="left")

        # Thin green accent line under banner
        ctk.CTkFrame(self.overlay, height=2, fg_color=ACCENT_DARK,
                     corner_radius=0).pack(fill="x", side="top")

        self.flash_label = ctk.CTkLabel(self.banner, text="",
                                        text_color=ACCENT,
                                        font=ctk.CTkFont(size=12, weight="bold"))
        self.flash_label.pack(side="right", padx=18)

        self.stage = ctk.CTkFrame(self.overlay, fg_color="transparent")
        self.stage.pack(fill="both", expand=True)

        self.views: dict[str, BaseView] = {
            "login":     AuthView(self.stage, self),
            "register":  RegisterView(self.stage, self),
            "dashboard": DashboardView(self.stage, self),
            "receipt":   ReceiptView(self.stage, self),
        }
        for view in self.views.values():
            view.hide()

        self.bind("<Configure>", self._schedule_background_render)
        self.after_idle(self._render_background)
        self.show_view("login")

    def _load_background_source(self):
        if Image is None:
            return None
        for candidate in STADIUM_IMAGE_CANDIDATES:
            if candidate.exists():
                try:
                    return Image.open(candidate).convert("RGB")
                except Exception:
                    continue
        return None

    def _schedule_background_render(self, _event=None) -> None:
        if self._bg_source is None:
            return
        if self._bg_render_job is not None:
            try:
                self.after_cancel(self._bg_render_job)
            except Exception:
                pass
        self._bg_render_job = self.after(120, self._render_background)

    def _render_background(self) -> None:
        self._bg_render_job = None
        w = max(self.winfo_width(),  1)
        h = max(self.winfo_height(), 1)
        self.background.coords(self._bg_tint_id, 0, 0, w, h)
        if self._bg_source is None:
            return
        if (w, h) == self._bg_size:
            return
        try:
            if ImageOps is not None:
                resized = ImageOps.fit(self._bg_source, (w, h), method=Image.Resampling.LANCZOS)
            else:
                resized = self._bg_source.resize((w, h))
            self._bg_photo = ImageTk.PhotoImage(resized)
            self.background.itemconfigure(self._bg_image_id, image=self._bg_photo)
            self.background.coords(self._bg_image_id, 0, 0)
            self.background.tag_lower(self._bg_image_id, self._bg_tint_id)
            self._bg_size = (w, h)
        except Exception:
            pass

    def set_user(self, user: storage.UserRecord) -> None:
        self.current_user = user
        dashboard = self.views["dashboard"]
        assert isinstance(dashboard, DashboardView)
        dashboard.set_user(user)

    def flash(self, message: str) -> None:
        self.flash_label.configure(text=message)
        self.after(3500, lambda: self.flash_label.configure(text=""))

    def logout(self) -> None:
        self.current_user        = None
        self.current_reservation = None
        self.show_view("login")

    def show_view(self, name: str) -> None:
        for view_name, view in self.views.items():
            (view.show if view_name == name else view.hide)()
        if name == "dashboard":
            self.views["dashboard"].refresh()          # type: ignore[attr-defined]
            self.after_idle(self._fit_dashboard)

    def _fit_dashboard(self) -> None:
        dashboard = self.views["dashboard"]
        if isinstance(dashboard, DashboardView):
            dashboard.content.configure(width=max(self.winfo_width() - 270, 700))

    def open_reservation(self, terrain: storage.TerrainRecord) -> None:
        ReservationDialog(self, terrain)

    def show_receipt(self, reservation_id: int) -> None:
        res = storage.get_reservation(reservation_id)
        self.current_reservation = res
        receipt = self.views["receipt"]
        assert isinstance(receipt, ReceiptView)
        receipt.set_reservation(res)
        self.show_view("receipt")


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    app = ReservationApp()
    app.mainloop()


if __name__ == "__main__":
    main()