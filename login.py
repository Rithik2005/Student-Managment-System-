"""
login.py – Professional login window for EduTrack Student Management System.
Uses database-based authentication (no hardcoded credentials).
Launches the main dashboard within the same Python process on success.
"""

import tkinter as tk
from tkinter import messagebox
import database  # ensures DB is initialised with absolute path


# ─────────────────────────────────────────────
#  Colour palette (matches main.py dark theme)
# ─────────────────────────────────────────────
BG        = "#0d0f1a"
CARD      = "#13162b"
ACCENT    = "#6c63ff"
ACCENT2   = "#00d4ff"
SUCCESS   = "#00c896"
DANGER    = "#ff4d6d"
TXT_PRI   = "#e8eaf6"
TXT_SEC   = "#8b92b8"
BORDER    = "#1e2240"
ENTRY_BG  = "#1a1f3a"


def build_login(root: tk.Tk, on_success):
    """
    Build the login UI inside `root`.
    `on_success` is a callable invoked when credentials are verified.
    """
    root.title("EduTrack – Login")
    root.geometry("460x560")
    root.configure(bg=BG)
    root.resizable(False, False)

    # ── Center window ──────────────────────────────────────────────────
    root.update_idletasks()
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    x  = (sw - 460) // 2
    y  = (sh - 560) // 2
    root.geometry(f"460x560+{x}+{y}")

    # ── Outer card ─────────────────────────────────────────────────────
    card = tk.Frame(root, bg=CARD, bd=0, highlightthickness=1,
                    highlightbackground=BORDER)
    card.place(relx=0.5, rely=0.5, anchor="center", width=380, height=480)

    # ── Logo / header ──────────────────────────────────────────────────
    tk.Label(card, text="🎓", font=("Segoe UI", 42), bg=CARD,
             fg=ACCENT2).pack(pady=(30, 4))

    tk.Label(card, text="EduTrack", font=("Georgia", 26, "bold"),
             bg=CARD, fg=ACCENT2).pack()

    tk.Label(card, text="Student Management System",
             font=("Segoe UI", 11), bg=CARD, fg=TXT_SEC).pack(pady=(2, 20))

    # ── Divider ────────────────────────────────────────────────────────
    tk.Frame(card, bg=BORDER, height=1, width=320).pack(pady=(0, 18))

    # ── Username ───────────────────────────────────────────────────────
    tk.Label(card, text="Username", font=("Segoe UI", 10, "bold"),
             bg=CARD, fg=TXT_SEC, anchor="w").pack(anchor="w", padx=30)

    user_var = tk.StringVar()
    user_entry = tk.Entry(
        card, textvariable=user_var,
        font=("Segoe UI", 13), bg=ENTRY_BG, fg=TXT_PRI,
        insertbackground=TXT_PRI, relief="flat",
        bd=0, highlightthickness=1, highlightbackground=BORDER,
        highlightcolor=ACCENT
    )
    user_entry.pack(fill="x", padx=30, ipady=8, pady=(3, 12))

    # ── Password ───────────────────────────────────────────────────────
    tk.Label(card, text="Password", font=("Segoe UI", 10, "bold"),
             bg=CARD, fg=TXT_SEC, anchor="w").pack(anchor="w", padx=30)

    pass_var = tk.StringVar()
    pass_entry = tk.Entry(
        card, textvariable=pass_var, show="●",
        font=("Segoe UI", 13), bg=ENTRY_BG, fg=TXT_PRI,
        insertbackground=TXT_PRI, relief="flat",
        bd=0, highlightthickness=1, highlightbackground=BORDER,
        highlightcolor=ACCENT
    )
    pass_entry.pack(fill="x", padx=30, ipady=8, pady=(3, 8))

    # ── Show/Hide toggle ───────────────────────────────────────────────
    show_var = tk.BooleanVar(value=False)

    def toggle_show():
        pass_entry.config(show="" if show_var.get() else "●")

    tk.Checkbutton(
        card, text="Show password", variable=show_var,
        command=toggle_show,
        bg=CARD, fg=TXT_SEC, activebackground=CARD,
        activeforeground=TXT_PRI, selectcolor=ENTRY_BG,
        font=("Segoe UI", 9), cursor="hand2", bd=0
    ).pack(anchor="w", padx=32, pady=(0, 8))

    # ── Error label ────────────────────────────────────────────────────
    err_var = tk.StringVar()
    err_lbl = tk.Label(card, textvariable=err_var, font=("Segoe UI", 9),
                        bg=CARD, fg=DANGER)
    err_lbl.pack(pady=(0, 6))

    # ── Login action ───────────────────────────────────────────────────
    def do_login(event=None):
        username = user_var.get().strip()
        password = pass_var.get()

        if not username:
            err_var.set("⚠  Username is required.")
            user_entry.focus()
            return
        if not password:
            err_var.set("⚠  Password is required.")
            pass_entry.focus()
            return

        if database.authenticate(username, password):
            err_var.set("")
            root.withdraw()          # hide login – keep process alive for logout
            on_success(root, username)
        else:
            err_var.set("✘  Invalid username or password.")
            pass_entry.delete(0, "end")
            pass_entry.focus()

    # ── Login button ───────────────────────────────────────────────────
    login_btn = tk.Button(
        card, text="Login  →",
        font=("Segoe UI", 13, "bold"),
        bg=ACCENT, fg="white", activebackground="#5a52d5",
        activeforeground="white", relief="flat", cursor="hand2",
        bd=0, pady=10, command=do_login
    )
    login_btn.pack(fill="x", padx=30, pady=(4, 0))

    # Hover effects
    login_btn.bind("<Enter>", lambda e: login_btn.config(bg="#5a52d5"))
    login_btn.bind("<Leave>", lambda e: login_btn.config(bg=ACCENT))

    # Enter key triggers login
    root.bind("<Return>", do_login)

    # ── Hint ───────────────────────────────────────────────────────────
    tk.Label(card, text="Default: admin / Admin@1234",
             font=("Segoe UI", 8), bg=CARD, fg=TXT_SEC).pack(pady=(10, 0))

    user_entry.focus()


# ─────────────────────────────────────────────
#  Stand-alone entry (when run directly)
# ─────────────────────────────────────────────
if __name__ == "__main__":
    from app import start_app
    start_app()