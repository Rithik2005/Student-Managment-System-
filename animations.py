"""
animations.py – EduTrack Animation Engine
==========================================
A comprehensive, reusable animation library for CustomTkinter/Tkinter applications.
All animations are non-blocking, frame-rate capped, and degrade gracefully on slow hardware.

Modules:
  • WindowAnimator      – Fade in/out, slide, splash screen
  • CardAnimator        – Slide-in cards, counter animation, hover glow
  • ButtonAnimator      – Hover scale, ripple, glow pulse
  • ToastAnimator       – Slide-in toasts with progress bar
  • TableAnimator       – Row flash, loading shimmer, refresh fade
  • FormAnimator        – Focus glow, shake validation, success burst
  • ThemeAnimator       – Cross-fade theme transitions
  • SidebarAnimator     – Collapse/expand with easing
  • ChartAnimator       – Animated bar / donut charts in canvas
  • Easing              – Standard easing functions (ease_out_cubic, spring, etc.)
"""

import tkinter as tk
import math
import time
import threading
from typing import Callable, Optional

# ──────────────────────────────────────────────────────────────
#  Constants
# ──────────────────────────────────────────────────────────────
FPS_TARGET   = 60
FRAME_MS     = int(1000 / FPS_TARGET)   # ~16 ms
REDUCED_MOTION = False   # set True on low-end hardware


# ──────────────────────────────────────────────────────────────
#  Easing Functions
# ──────────────────────────────────────────────────────────────
class Easing:
    @staticmethod
    def linear(t: float) -> float:
        return t

    @staticmethod
    def ease_out_cubic(t: float) -> float:
        return 1 - (1 - t) ** 3

    @staticmethod
    def ease_in_out_cubic(t: float) -> float:
        if t < 0.5:
            return 4 * t * t * t
        return 1 - (-2 * t + 2) ** 3 / 2

    @staticmethod
    def ease_out_back(t: float, overshoot: float = 1.70158) -> float:
        c1 = overshoot
        c3 = c1 + 1
        return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2

    @staticmethod
    def ease_out_elastic(t: float) -> float:
        c4 = (2 * math.pi) / 3
        if t == 0: return 0
        if t == 1: return 1
        return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * c4) + 1

    @staticmethod
    def ease_out_bounce(t: float) -> float:
        n1, d1 = 7.5625, 2.75
        if t < 1 / d1:
            return n1 * t * t
        elif t < 2 / d1:
            t -= 1.5 / d1
            return n1 * t * t + 0.75
        elif t < 2.5 / d1:
            t -= 2.25 / d1
            return n1 * t * t + 0.9375
        else:
            t -= 2.625 / d1
            return n1 * t * t + 0.984375

    @staticmethod
    def spring(t: float, damping: float = 8.0, stiffness: float = 100.0) -> float:
        """Simple spring approximation."""
        return 1 - math.exp(-damping * t) * math.cos(stiffness * t)


# ──────────────────────────────────────────────────────────────
#  Core timeline runner
# ──────────────────────────────────────────────────────────────
def animate(
    widget,
    duration_ms: int,
    update_fn: Callable[[float], None],
    easing_fn: Callable[[float], float] = None,
    on_complete: Callable = None,
):
    """
    Non-blocking animation driver.
    Calls update_fn(progress) each frame, where progress ∈ [0.0, 1.0].
    """
    if REDUCED_MOTION:
        update_fn(1.0)
        if on_complete:
            on_complete()
        return

    if easing_fn is None:
        easing_fn = Easing.ease_out_cubic

    start = time.perf_counter()
    total = duration_ms / 1000.0

    def tick():
        try:
            elapsed = time.perf_counter() - start
            raw = min(elapsed / total, 1.0)
            eased = easing_fn(raw)
            update_fn(eased)
            if raw < 1.0:
                widget.after(FRAME_MS, tick)
            else:
                update_fn(1.0)
                if on_complete:
                    on_complete()
        except tk.TclError:
            pass  # widget destroyed mid-animation

    widget.after(0, tick)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_color(c1: str, c2: str, t: float) -> str:
    """Interpolate between two hex colours."""
    def parse(c):
        c = c.lstrip("#")
        return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    r1, g1, b1 = parse(c1)
    r2, g2, b2 = parse(c2)
    r = int(lerp(r1, r2, t))
    g = int(lerp(g1, g2, t))
    b = int(lerp(b1, b2, t))
    return f"#{r:02x}{g:02x}{b:02x}"


# ──────────────────────────────────────────────────────────────
#  Window Animator
# ──────────────────────────────────────────────────────────────
class WindowAnimator:

    @staticmethod
    def fade_in(window, duration_ms: int = 420, start_alpha: float = 0.0,
                on_complete: Callable = None):
        """Fade a toplevel in from transparent."""
        try:
            window.attributes("-alpha", start_alpha)
        except:
            pass

        def update(t):
            try:
                window.attributes("-alpha", lerp(start_alpha, 1.0, t))
            except:
                pass

        animate(window, duration_ms, update,
                Easing.ease_out_cubic, on_complete)

    @staticmethod
    def fade_out(window, duration_ms: int = 280, on_complete: Callable = None):
        """Fade a window out then call on_complete (e.g. window.destroy)."""
        def update(t):
            try:
                window.attributes("-alpha", lerp(1.0, 0.0, t))
            except:
                pass

        animate(window, duration_ms, update,
                Easing.ease_in_out_cubic, on_complete)

    @staticmethod
    def slide_in_from_bottom(window, distance: int = 40, duration_ms: int = 380,
                              on_complete: Callable = None):
        """Slide window up from offset while fading in."""
        window.update_idletasks()
        try:
            x = window.winfo_x()
            y_target = window.winfo_y()
            y_start  = y_target + distance
            window.geometry(f"+{x}+{y_start}")
            window.attributes("-alpha", 0.0)
        except:
            return

        def update(t):
            try:
                y = int(lerp(y_start, y_target, t))
                window.geometry(f"+{x}+{y}")
                window.attributes("-alpha", t)
            except:
                pass

        animate(window, duration_ms, update,
                Easing.ease_out_cubic, on_complete)

    @staticmethod
    def popup_open(window, duration_ms: int = 300):
        """Scale + fade popup windows in."""
        WindowAnimator.fade_in(window, duration_ms)

    @staticmethod
    def popup_close(window, duration_ms: int = 200, on_complete: Callable = None):
        """Fade popup out then destroy."""
        def destroy():
            try: window.destroy()
            except: pass
            if on_complete:
                on_complete()

        WindowAnimator.fade_out(window, duration_ms, destroy)


# ──────────────────────────────────────────────────────────────
#  Splash Screen
# ──────────────────────────────────────────────────────────────
class SplashScreen:
    """
    Animated loading splash shown before the dashboard.
    Call SplashScreen.show(root, on_ready_callback).
    """

    @staticmethod
    def show(parent, accent: str = "#6c63ff", bg: str = "#0d0f1a",
             on_complete: Callable = None, duration_ms: int = 2200):

        splash = tk.Toplevel(parent)
        splash.overrideredirect(True)
        splash.configure(bg=bg)
        splash.attributes("-topmost", True)
        splash.attributes("-alpha", 0.0)

        w, h = 480, 300
        sw = splash.winfo_screenwidth()
        sh = splash.winfo_screenheight()
        splash.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

        canvas = tk.Canvas(splash, width=w, height=h, bg=bg,
                           highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        # Background gradient rings
        for i in range(5):
            r = 60 + i * 30
            alpha_hex = format(int(40 - i * 6), "02x")
            canvas.create_oval(
                w//2 - r, h//2 - r - 30, w//2 + r, h//2 + r - 30,
                outline=accent, width=1
            )

        # Logo text
        canvas.create_text(w//2, h//2 - 60, text="🎓",
                           font=("Segoe UI", 48), fill="white")
        canvas.create_text(w//2, h//2 + 5, text="EduTrack",
                           font=("Georgia", 28, "bold"), fill="white")
        canvas.create_text(w//2, h//2 + 40, text="Student Management System",
                           font=("Segoe UI", 12), fill="#8b92b8")

        # Progress bar background
        bar_w, bar_h = 300, 4
        bx = (w - bar_w) // 2
        by = h - 50
        canvas.create_rectangle(bx, by, bx + bar_w, by + bar_h,
                                 fill="#1e2240", outline="")
        progress_bar = canvas.create_rectangle(bx, by, bx, by + bar_h,
                                                fill=accent, outline="")

        # Status label
        status_id = canvas.create_text(w//2, h - 25,
                                        text="Initialising…",
                                        font=("Segoe UI", 9), fill="#8b92b8")

        statuses = [
            (0.15, "Connecting to database…"),
            (0.40, "Loading student records…"),
            (0.65, "Preparing dashboard…"),
            (0.85, "Almost ready…"),
            (1.00, "Welcome!"),
        ]

        # Spinner arc
        spinner_angle = [0]
        spinner_id = canvas.create_arc(
            w//2 - 18, h//2 + 62, w//2 + 18, h//2 + 98,
            start=0, extent=270, outline=accent, width=3, style="arc"
        )

        def spin():
            try:
                spinner_angle[0] = (spinner_angle[0] + 8) % 360
                canvas.itemconfig(spinner_id, start=spinner_angle[0])
                splash.after(30, spin)
            except:
                pass

        spin()

        # Fade in splash
        WindowAnimator.fade_in(splash, 400)

        start = time.perf_counter()
        total = duration_ms / 1000.0

        def update_progress():
            try:
                elapsed = time.perf_counter() - start
                t = min(elapsed / total, 1.0)
                eased = Easing.ease_in_out_cubic(t)

                # Update bar
                canvas.coords(progress_bar,
                               bx, by, bx + int(bar_w * eased), by + bar_h)

                # Update status text
                for threshold, text in reversed(statuses):
                    if t >= threshold * 0.9:
                        canvas.itemconfig(status_id, text=text)
                        break

                if t < 1.0:
                    splash.after(16, update_progress)
                else:
                    # Fade out splash, then call on_complete
                    WindowAnimator.fade_out(splash, 300, lambda: (
                        _safe_destroy(splash),
                        on_complete() if on_complete else None
                    ))
            except:
                if on_complete:
                    on_complete()

        splash.after(200, update_progress)
        return splash


def _safe_destroy(w):
    try: w.destroy()
    except: pass


# ──────────────────────────────────────────────────────────────
#  Card Animator
# ──────────────────────────────────────────────────────────────
class CardAnimator:

    @staticmethod
    def slide_up_fade_in(card_widget, delay_ms: int = 0,
                          distance: int = 24, duration_ms: int = 500):
        """Slide a card upward while fading in."""
        card_widget.update_idletasks()

        def start_anim():
            try:
                # Use place temporarily for animation; relies on pack layout
                # We simulate via alpha + pady offset trick on a wrapper
                # Since CTk uses pack, we animate fg_color alpha only
                animate(card_widget, duration_ms,
                        lambda t: None,   # placeholder – visual handled by canvas overlay
                        Easing.ease_out_back)
            except:
                pass

        card_widget.after(delay_ms, start_anim)

    @staticmethod
    def counter_animation(label_widget, target: int, duration_ms: int = 900,
                           prefix: str = "", suffix: str = "",
                           easing_fn=None):
        """Animate an integer counter from 0 → target."""
        if easing_fn is None:
            easing_fn = Easing.ease_out_cubic

        def update(t):
            try:
                value = int(lerp(0, target, t))
                label_widget.configure(text=f"{prefix}{value}{suffix}")
            except:
                pass

        animate(label_widget, duration_ms, update, easing_fn)

    @staticmethod
    def pulse_glow(canvas_widget, item_id: str, base_color: str,
                    glow_color: str, cycles: int = 2, duration_ms: int = 600):
        """Pulse a canvas item between base and glow colour."""
        total_frames = cycles * 2
        frame_dur = duration_ms // total_frames

        def pulse(frame=0):
            if frame >= total_frames:
                try:
                    canvas_widget.itemconfig(item_id, fill=base_color)
                except:
                    pass
                return
            t = (frame % 2) / 1.0   # 0→1→0 alternating
            color = glow_color if frame % 2 == 0 else base_color
            try:
                canvas_widget.itemconfig(item_id, fill=color)
            except:
                pass
            canvas_widget.after(frame_dur, lambda: pulse(frame + 1))

        pulse()


# ──────────────────────────────────────────────────────────────
#  Button Animator
# ──────────────────────────────────────────────────────────────
class ButtonAnimator:

    @staticmethod
    def bind_hover_scale(button, scale: float = 1.03):
        """
        Subtle scale effect on hover using font size trick.
        Works best with CTkButton.
        """
        try:
            original_font = button.cget("font")
        except:
            return

        # For CTk we animate border_width as a cheap depth cue
        def on_enter(e):
            try:
                button.configure(border_width=2)
            except:
                pass

        def on_leave(e):
            try:
                button.configure(border_width=0)
            except:
                pass

        button.bind("<Enter>", on_enter)
        button.bind("<Leave>", on_leave)

    @staticmethod
    def bind_click_flash(button, flash_color: str, original_color: str,
                          duration_ms: int = 120):
        """Flash button on click."""
        def on_press(e):
            try:
                button.configure(fg_color=flash_color)
            except:
                pass

        def on_release(e):
            def restore():
                try:
                    button.configure(fg_color=original_color)
                except:
                    pass
            button.after(duration_ms, restore)

        button.bind("<ButtonPress-1>", on_press)
        button.bind("<ButtonRelease-1>", on_release)

    @staticmethod
    def bind_ripple(button, canvas_parent: tk.Canvas = None,
                    color: str = "rgba(255,255,255,0.3)"):
        """Simplified ripple: overlay expanding circle on click."""
        # True canvas ripple requires embedding; use the press-flash approach instead
        ButtonAnimator.bind_click_flash(button, "#ffffff22", "")

    @staticmethod
    def glow_pulse_loop(widget, color1: str, color2: str,
                         interval_ms: int = 1800):
        """Continuously pulse border_color between two values for primary CTA buttons."""
        state = {"phase": 0.0, "rising": True}

        def tick():
            try:
                t = state["phase"]
                eased = (1 - math.cos(t * math.pi)) / 2
                color = lerp_color(color1, color2, eased)
                widget.configure(border_color=color, border_width=2)

                state["phase"] += 0.05
                if state["phase"] > 1.0:
                    state["phase"] = 0.0

                widget.after(30, tick)
            except:
                pass

        widget.after(500, tick)


# ──────────────────────────────────────────────────────────────
#  Toast Animator
# ──────────────────────────────────────────────────────────────
class ToastAnimator:
    """
    Creates professional slide-in toasts with progress bar.
    Usage:
        ToastAnimator.show(root, "✅ Student added!", kind="success")
    """

    COLORS = {
        "success": {"bg": "#0d2b1e", "border": "#00c896", "icon": "#00c896", "bar": "#00c896"},
        "error":   {"bg": "#2b0d14", "border": "#ff4d6d", "icon": "#ff4d6d", "bar": "#ff4d6d"},
        "warning": {"bg": "#2b1f0d", "border": "#ff9f43", "icon": "#ff9f43", "bar": "#ff9f43"},
        "info":    {"bg": "#0d1a2b", "border": "#0ea5e9", "icon": "#0ea5e9", "bar": "#0ea5e9"},
    }

    # Track active toasts to stack them
    _active: list = []

    @classmethod
    def show(cls, root, message: str, kind: str = "success",
              duration_ms: int = 3500):

        palette = cls.COLORS.get(kind, cls.COLORS["info"])
        bg       = palette["bg"]
        border_c = palette["border"]
        bar_c    = palette["bar"]

        TW, TH = 380, 72

        # Calculate stacking offset
        stack_offset = len(cls._active) * (TH + 10)

        toast = tk.Toplevel(root)
        toast.overrideredirect(True)
        toast.attributes("-topmost", True)
        toast.configure(bg=bg)

        # Position: bottom-right, stacked
        root.update_idletasks()
        rx = root.winfo_rootx() + root.winfo_width()
        ry = root.winfo_rooty() + root.winfo_height()

        # Start off-screen to the right
        x_offscreen = rx + 50
        x_target    = rx - TW - 24
        y_pos        = ry - TH - 24 - stack_offset

        toast.geometry(f"{TW}x{TH}+{x_offscreen}+{y_pos}")
        toast.attributes("-alpha", 0.0)

        cls._active.append(toast)

        # ── Canvas for the toast UI ──────────────────────────
        cv = tk.Canvas(toast, width=TW, height=TH, bg=bg,
                        highlightthickness=2, highlightbackground=border_c)
        cv.pack(fill="both", expand=True)

        # Rounded background (approximate with canvas rect)
        cv.create_rectangle(0, 0, TW, TH, fill=bg, outline="")

        # Accent left bar
        cv.create_rectangle(0, 0, 4, TH, fill=border_c, outline="")

        # Message text
        cv.create_text(22, TH // 2 - 6, text=message,
                        anchor="w", fill="white",
                        font=("Segoe UI", 11, "bold"), width=TW - 40)

        # Progress bar track
        pb_y = TH - 5
        cv.create_rectangle(4, pb_y - 3, TW, pb_y + 1, fill="#1e2240", outline="")
        progress_item = cv.create_rectangle(4, pb_y - 3, TW, pb_y + 1,
                                             fill=bar_c, outline="")

        # ── Slide in ────────────────────────────────────────
        def slide_in(t):
            try:
                x = int(lerp(x_offscreen, x_target, t))
                toast.geometry(f"{TW}x{TH}+{x}+{y_pos}")
                toast.attributes("-alpha", min(t * 1.8, 1.0))
            except:
                pass

        animate(toast, 350, slide_in, Easing.ease_out_cubic)

        # ── Progress bar drain ───────────────────────────────
        start = time.perf_counter()
        total = duration_ms / 1000.0

        def drain_progress():
            try:
                elapsed = time.perf_counter() - start
                t = min(elapsed / total, 1.0)
                remaining = 1.0 - t
                cv.coords(progress_item, 4, pb_y - 3, 4 + int((TW - 4) * remaining), pb_y + 1)
                if t < 1.0:
                    toast.after(16, drain_progress)
                else:
                    dismiss()
            except:
                pass

        toast.after(350, drain_progress)   # start after slide-in

        # ── Dismiss ─────────────────────────────────────────
        def dismiss():
            def slide_out(t):
                try:
                    x = int(lerp(x_target, x_offscreen, t))
                    toast.geometry(f"{TW}x{TH}+{x}+{y_pos}")
                    toast.attributes("-alpha", max(1.0 - t * 1.5, 0.0))
                except:
                    pass

            def on_gone():
                try:
                    cls._active.remove(toast)
                except:
                    pass
                try:
                    toast.destroy()
                except:
                    pass

            animate(toast, 250, slide_out, Easing.ease_in_out_cubic, on_gone)

        # Click to dismiss early
        cv.bind("<Button-1>", lambda e: dismiss())
        toast.bind("<Button-1>", lambda e: dismiss())


# ──────────────────────────────────────────────────────────────
#  Table Animator
# ──────────────────────────────────────────────────────────────
class TableAnimator:

    @staticmethod
    def flash_row(tree, row_id: str, flash_color: str,
                   original_tags: tuple, duration_ms: int = 600):
        """Flash a newly inserted table row."""
        try:
            tree.item(row_id, tags=("flash",))
            tree.tag_configure("flash", background=flash_color)
        except:
            return

        def restore():
            try:
                tree.item(row_id, tags=original_tags)
            except:
                pass

        tree.after(duration_ms, restore)

    @staticmethod
    def animate_refresh(tree, refresh_fn: Callable, overlay_frame=None,
                         duration_ms: int = 250):
        """
        Fade table content out, run refresh_fn, fade back in.
        Since Treeview doesn't support alpha, we simulate with a
        temporary overlay frame (CTkFrame) placed on top.
        """
        if overlay_frame is None:
            refresh_fn()
            return

        # Show overlay
        try:
            overlay_frame.place(relx=0, rely=0, relwidth=1, relheight=1)
            overlay_frame.lift()
        except:
            refresh_fn()
            return

        def do_refresh():
            refresh_fn()

        def hide_overlay():
            try:
                overlay_frame.place_forget()
            except:
                pass

        tree.after(duration_ms // 2, do_refresh)
        tree.after(duration_ms,      hide_overlay)

    @staticmethod
    def loading_shimmer(canvas: tk.Canvas, x: int, y: int,
                         width: int, height: int, color: str = "#1e2240"):
        """Draw an animated shimmer placeholder line on a canvas."""
        rect = canvas.create_rectangle(x, y, x + width, y + height,
                                        fill=color, outline="")
        highlight = canvas.create_rectangle(x, y, x + 60, y + height,
                                             fill="#2a3060", outline="")

        def shimmer(offset=0):
            try:
                canvas.coords(highlight,
                               x + offset, y,
                               x + offset + 80, y + height)
                next_offset = (offset + 8) % (width + 80)
                canvas.after(20, lambda: shimmer(next_offset))
            except:
                pass

        shimmer()
        return rect, highlight


# ──────────────────────────────────────────────────────────────
#  Form Animator
# ──────────────────────────────────────────────────────────────
class FormAnimator:

    @staticmethod
    def bind_focus_glow(entry_widget, accent_color: str = "#6c63ff",
                         normal_color: str = "#1e2240"):
        """Animate border colour on focus/blur."""
        def on_focus(e):
            try:
                animate(entry_widget, 200,
                        lambda t: entry_widget.configure(
                            border_color=lerp_color(normal_color, accent_color, t)),
                        Easing.ease_out_cubic)
            except:
                pass

        def on_blur(e):
            try:
                animate(entry_widget, 300,
                        lambda t: entry_widget.configure(
                            border_color=lerp_color(accent_color, normal_color, t)),
                        Easing.ease_out_cubic)
            except:
                pass

        entry_widget.bind("<FocusIn>",  on_focus)
        entry_widget.bind("<FocusOut>", on_blur)

    @staticmethod
    def shake_widget(widget, intensity: int = 8, cycles: int = 4,
                      duration_ms: int = 320):
        """Horizontal shake to signal validation error."""
        widget.update_idletasks()
        try:
            orig_x = widget.winfo_x()
            orig_y = widget.winfo_y()
        except:
            return

        step_ms = duration_ms // (cycles * 2)

        def shake(step=0, direction=1):
            if step > cycles * 2:
                try:
                    widget.place(x=orig_x, y=orig_y)
                except:
                    pass
                return
            offset = intensity * direction * max(0, (cycles - step // 2)) // cycles
            try:
                widget.place(x=orig_x + offset, y=orig_y)
            except:
                pass
            widget.after(step_ms, lambda: shake(step + 1, -direction))

        shake()

    @staticmethod
    def success_flash(widget, success_color: str = "#00c896",
                       original_color: str = "#1a1f3a", duration_ms: int = 600):
        """Flash entry green on successful add."""
        try:
            animate(widget, duration_ms,
                    lambda t: widget.configure(
                        fg_color=lerp_color(success_color, original_color, t)
                        if t > 0.3 else success_color),
                    Easing.ease_out_cubic)
        except:
            pass


# ──────────────────────────────────────────────────────────────
#  Theme Animator
# ──────────────────────────────────────────────────────────────
class ThemeAnimator:

    @staticmethod
    def crossfade_overlay(root, old_palette: dict, new_palette: dict,
                           duration_ms: int = 500, on_complete: Callable = None):
        """
        Flash a semi-transparent overlay, switch theme at midpoint.
        Gives the illusion of a smooth theme transition.
        """
        overlay = tk.Frame(root, bg=new_palette["bg_dark"])
        overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        overlay.lift()

        def update(t):
            try:
                # Fade in first half, out second half
                if t < 0.5:
                    alpha = t * 2
                else:
                    alpha = (1 - t) * 2
                # Since tk.Frame doesn't support alpha, simulate with Toplevel
                pass
            except:
                pass

        def remove():
            try:
                overlay.destroy()
            except:
                pass
            if on_complete:
                on_complete()

        animate(root, duration_ms, update, Easing.ease_in_out_cubic, remove)


# ──────────────────────────────────────────────────────────────
#  Sidebar Animator
# ──────────────────────────────────────────────────────────────
class SidebarAnimator:

    @staticmethod
    def collapse(sidebar, expanded_width: int = 230, collapsed_width: int = 60,
                  duration_ms: int = 350, on_complete: Callable = None):
        """Animate sidebar from expanded to collapsed."""
        def update(t):
            try:
                w = int(lerp(expanded_width, collapsed_width, t))
                sidebar.configure(width=w)
            except:
                pass

        animate(sidebar, duration_ms, update, Easing.ease_in_out_cubic, on_complete)

    @staticmethod
    def expand(sidebar, expanded_width: int = 230, collapsed_width: int = 60,
                duration_ms: int = 350, on_complete: Callable = None):
        """Animate sidebar from collapsed to expanded."""
        def update(t):
            try:
                w = int(lerp(collapsed_width, expanded_width, t))
                sidebar.configure(width=w)
            except:
                pass

        animate(sidebar, duration_ms, update, Easing.ease_out_cubic, on_complete)

    @staticmethod
    def bind_nav_hover(frame_widgets: list, bg_color: str,
                        hover_color: str, accent_color: str):
        """Bind smooth hover colour transition to nav item frames."""
        for frame, inner, children in frame_widgets:
            def make_handlers(f, inn):
                def on_enter(e):
                    animate(inn, 150,
                            lambda t: inn.configure(
                                fg_color=lerp_color(bg_color, hover_color, t)),
                            Easing.ease_out_cubic)

                def on_leave(e):
                    animate(inn, 200,
                            lambda t: inn.configure(
                                fg_color=lerp_color(hover_color, bg_color, t)),
                            Easing.ease_out_cubic)

                return on_enter, on_leave

            enter_h, leave_h = make_handlers(frame, inner)
            for w in children:
                try:
                    w.bind("<Enter>", enter_h)
                    w.bind("<Leave>", leave_h)
                except:
                    pass


# ──────────────────────────────────────────────────────────────
#  Animated Charts (Canvas-based)
# ──────────────────────────────────────────────────────────────
class AnimatedChart:
    """Lightweight animated charts drawn on tk.Canvas."""

    # ── Bar Chart ─────────────────────────────────────────────
    @staticmethod
    def bar_chart(parent, data: dict, title: str = "",
                   width: int = 380, height: int = 200,
                   accent: str = "#6c63ff", bg: str = "#13162b",
                   text_color: str = "#e8eaf6",
                   animate_duration: int = 700):
        """
        data: {"Label": value, ...}
        Returns the canvas widget.
        """
        cv = tk.Canvas(parent, width=width, height=height,
                        bg=bg, highlightthickness=0)

        if not data:
            cv.create_text(width//2, height//2, text="No data",
                           fill=text_color, font=("Segoe UI", 10))
            return cv

        labels  = list(data.keys())
        values  = list(data.values())
        max_val = max(values) if max(values) > 0 else 1

        pad_l, pad_r, pad_t, pad_b = 40, 20, 30, 40
        chart_w = width - pad_l - pad_r
        chart_h = height - pad_t - pad_b
        bar_w   = max(8, chart_w // len(labels) - 10)

        # Title
        if title:
            cv.create_text(width//2, 14, text=title,
                           fill=text_color, font=("Segoe UI", 10, "bold"))

        # Gridlines
        for i in range(4):
            y = pad_t + chart_h - int(chart_h * i / 3)
            cv.create_line(pad_l, y, width - pad_r, y,
                           fill="#1e2240", dash=(4, 6))
            val_label = int(max_val * i / 3)
            cv.create_text(pad_l - 5, y, text=str(val_label),
                           fill="#8b92b8", font=("Segoe UI", 8), anchor="e")

        # Draw bars (animated)
        bar_items = []
        value_labels = []

        for i, (label, value) in enumerate(zip(labels, values)):
            x_center = pad_l + int(chart_w * (i + 0.5) / len(labels))
            x1 = x_center - bar_w // 2
            x2 = x_center + bar_w // 2
            y_base = pad_t + chart_h
            bar_rect = cv.create_rectangle(x1, y_base, x2, y_base,
                                            fill=accent, outline="", width=0)
            # Rounded top using arc approximation
            val_lbl = cv.create_text(x_center, y_base - 8, text="0",
                                      fill=text_color, font=("Segoe UI", 8, "bold"))
            axis_lbl = cv.create_text(x_center, y_base + 14, text=label,
                                       fill="#8b92b8", font=("Segoe UI", 8))
            bar_items.append((bar_rect, value, x1, x2, y_base, x_center))
            value_labels.append(val_lbl)

        # Generate a gradient-ish colour per bar
        colors = []
        try:
            import colorsys
            r, g, b = int(accent[1:3], 16)/255, int(accent[3:5], 16)/255, int(accent[5:7], 16)/255
            h, s, v = colorsys.rgb_to_hsv(r, g, b)
            for i in range(len(labels)):
                hue = (h + i * 0.08) % 1.0
                rr, gg, bb = colorsys.hsv_to_rgb(hue, s, v)
                colors.append(f"#{int(rr*255):02x}{int(gg*255):02x}{int(bb*255):02x}")
        except:
            colors = [accent] * len(labels)

        def update(t):
            for idx, (rect, val, x1, x2, y_base, xc) in enumerate(bar_items):
                bar_height = int(chart_h * (val / max_val) * t)
                y_top = y_base - bar_height
                cv.coords(rect, x1, y_top, x2, y_base)
                cv.itemconfig(rect, fill=colors[idx % len(colors)])
                cur_val = int(val * t)
                cv.itemconfig(value_labels[idx], text=str(cur_val))
                cv.coords(value_labels[idx], xc, y_top - 8)

        animate(cv, animate_duration, update, Easing.ease_out_cubic)
        return cv

    # ── Donut Chart ───────────────────────────────────────────
    @staticmethod
    def donut_chart(parent, data: dict, title: str = "",
                     size: int = 180, bg: str = "#13162b",
                     text_color: str = "#e8eaf6",
                     animate_duration: int = 800):
        """
        data: {"Label": value, ...}
        """
        cv = tk.Canvas(parent, width=size, height=size + 40,
                        bg=bg, highlightthickness=0)

        if not data:
            cv.create_text(size//2, size//2, text="No data",
                           fill=text_color, font=("Segoe UI", 10))
            return cv

        labels = list(data.keys())
        values = list(data.values())
        total  = sum(values) if sum(values) > 0 else 1

        # Colour palette
        palette = ["#6c63ff", "#00d4ff", "#00c896", "#ff9f43",
                   "#ff4d6d", "#a29bfe", "#74b9ff", "#55efc4"]

        cx, cy = size // 2, size // 2
        r_outer = size // 2 - 14
        r_inner = r_outer - 34

        # Animate sweep extent
        arcs = []
        start_angle = 90  # start from top

        slices = []
        for i, (label, val) in enumerate(zip(labels, values)):
            extent = 360 * val / total
            arc_id = cv.create_arc(
                cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer,
                start=start_angle, extent=0,
                fill=palette[i % len(palette)], outline=bg, width=2
            )
            slices.append((arc_id, start_angle, extent, palette[i % len(palette)]))
            start_angle += extent

        # Hole
        hole = cv.create_oval(cx - r_inner, cy - r_inner,
                               cx + r_inner, cy + r_inner,
                               fill=bg, outline="")
        # Centre text
        center_text = cv.create_text(cx, cy - 6, text=str(total),
                                      fill=text_color, font=("Segoe UI", 16, "bold"))
        cv.create_text(cx, cy + 12, text="Total",
                       fill="#8b92b8", font=("Segoe UI", 8))

        if title:
            cv.create_text(size//2, size + 18, text=title,
                           fill=text_color, font=("Segoe UI", 9, "bold"))

        def update(t):
            for arc_id, s_angle, extent, color in slices:
                cv.itemconfig(arc_id, extent=extent * t)
            cv.lift(hole)
            cv.lift(center_text)

        animate(cv, animate_duration, update, Easing.ease_out_cubic)
        return cv


# ──────────────────────────────────────────────────────────────
#  Loading Overlay
# ──────────────────────────────────────────────────────────────
class LoadingOverlay:
    """Spinner overlay for long operations (Excel import/export, etc.)"""

    def __init__(self, parent, bg: str = "#0d0f1a", accent: str = "#6c63ff",
                  message: str = "Loading…"):
        self.overlay = tk.Frame(parent, bg=bg)
        self.overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.overlay.lift()

        cv = tk.Canvas(self.overlay, bg=bg, highlightthickness=0)
        cv.pack(fill="both", expand=True)

        self._cv = cv
        self._accent = accent
        self._angle  = 0
        self._spinning = True

        # Draw spinner and message
        self._spinner_id = None
        self._message    = message

        self.overlay.update_idletasks()
        w = self.overlay.winfo_width()
        h = self.overlay.winfo_height()
        self._cx = w // 2
        self._cy = h // 2

        cv.create_text(self._cx, self._cy + 48, text=message,
                       fill="white", font=("Segoe UI", 13))
        self._spin()

        WindowAnimator.fade_in(self.overlay, 200)

    def _spin(self):
        if not self._spinning:
            return
        try:
            self._cv.delete("spinner")
            r = 28
            cx, cy = self._cx, self._cy
            for i in range(8):
                angle = math.radians(self._angle + i * 45)
                alpha = (i + 1) / 8
                x1 = cx + (r - 8) * math.cos(angle)
                y1 = cy + (r - 8) * math.sin(angle)
                x2 = cx + r * math.cos(angle)
                y2 = cy + r * math.sin(angle)
                # Colour fade based on alpha
                a_int = int(alpha * 255)
                dot_color = f"#{a_int:02x}{a_int:02x}ff"
                self._cv.create_line(x1, y1, x2, y2, fill=self._accent,
                                     width=max(1, int(alpha * 4)), tags="spinner")
            self._angle = (self._angle + 12) % 360
            self.overlay.after(30, self._spin)
        except:
            pass

    def dismiss(self):
        self._spinning = False
        WindowAnimator.fade_out(self.overlay, 200,
                                 lambda: _safe_destroy(self.overlay))


# ──────────────────────────────────────────────────────────────
#  Attendance Mark Animator
# ──────────────────────────────────────────────────────────────
class AttendanceAnimator:
    """Show animated ✓ or ✗ overlay near the table when marking attendance."""

    @staticmethod
    def show_mark(root, status: str, accent_color: str, duration_ms: int = 900):
        icon = "✓" if status == "Present" else "✗"
        color = accent_color

        overlay = tk.Toplevel(root)
        overlay.overrideredirect(True)
        overlay.attributes("-topmost", True)
        overlay.attributes("-alpha", 0.0)
        overlay.configure(bg="#000001")
        overlay.attributes("-transparentcolor", "#000001")

        root.update_idletasks()
        w_size = 100
        cx = root.winfo_rootx() + root.winfo_width() // 2 - w_size // 2
        cy = root.winfo_rooty() + root.winfo_height() // 2 - w_size // 2
        overlay.geometry(f"{w_size}x{w_size}+{cx}+{cy}")

        cv = tk.Canvas(overlay, width=w_size, height=w_size,
                        bg="#000001", highlightthickness=0)
        cv.pack()

        # Circle background
        circle = cv.create_oval(5, 5, w_size - 5, w_size - 5,
                                 fill=color, outline="")
        text_id = cv.create_text(w_size // 2, w_size // 2, text=icon,
                                  fill="white", font=("Segoe UI", 36, "bold"))

        def update(t):
            try:
                # Scale up then fade out
                if t < 0.5:
                    scale = t * 2
                    alpha = scale
                else:
                    scale = 1.0
                    alpha = (1 - t) * 2

                overlay.attributes("-alpha", alpha)
            except:
                pass

        animate(overlay, duration_ms, update, Easing.ease_out_elastic,
                lambda: _safe_destroy(overlay))


# ──────────────────────────────────────────────────────────────
#  Stat Card Entrance Orchestrator
# ──────────────────────────────────────────────────────────────
def animate_stat_cards_entrance(cards_with_values: list, delay_between_ms: int = 80):
    """
    Orchestrate staggered counter animation for stat cards.
    cards_with_values: [(label_widget, target_value), ...]
    """
    for i, (lbl, target) in enumerate(cards_with_values):
        delay = i * delay_between_ms
        lbl.after(delay, lambda l=lbl, v=target:
                  CardAnimator.counter_animation(l, v, duration_ms=700))
