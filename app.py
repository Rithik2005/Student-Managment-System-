"""
app.py – Single entry point for EduTrack Student Management System.
Run this file to start the application: python app.py

Flow:
    app.py  →  login window  →  (on success) main dashboard
                               ←  (on logout) login window re-shown
"""

import tkinter as tk
import database          # initialises DB & tables on import
import login
import main as main_app  # import as alias to avoid shadowing builtin


def start_app():
    """Build the root Tk window, attach the login UI, and start the event loop."""
    root = tk.Tk()
    root.title("EduTrack – Login")

    def on_login_success(login_root: tk.Tk, username: str):
        """Called by login.py when credentials are verified."""
        main_app.build_main(login_root, username)

    login.build_login(root, on_login_success)
    root.mainloop()


if __name__ == "__main__":
    start_app()
