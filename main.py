"""
main.py – EduTrack Student Management Dashboard  (Animated Edition)
===================================================================
All database access uses absolute paths via database.py.
Supports: CRUD, attendance (no duplicates), search (5 fields),
          Excel export/import, photo upload, dark/light mode, logout.

Animation layer powered by animations.py (non-blocking, frame-capped).
"""

import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date
import threading

import customtkinter as ctk

import database
import utils
from animations import (
    WindowAnimator, SplashScreen, CardAnimator, ButtonAnimator,
    ToastAnimator, TableAnimator, FormAnimator, ThemeAnimator,
    SidebarAnimator, AnimatedChart, LoadingOverlay, AttendanceAnimator,
    animate_stat_cards_entrance, Easing, animate, lerp_color,
    FRAME_MS
)

# ─────────────────────────────────────────────
#  Default appearance
# ─────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ─────────────────────────────────────────────
#  Dual-mode colour palettes
# ─────────────────────────────────────────────
DARK = {
    "bg_dark":        "#0d0f1a",
    "bg_card":        "#13162b",
    "bg_sidebar":     "#0b0d1c",
    "accent":         "#6c63ff",
    "accent_hover":   "#5a52d5",
    "accent2":        "#00d4ff",
    "success":        "#00c896",
    "success_hover":  "#00a87e",
    "danger":         "#ff4d6d",
    "danger_hover":   "#cc3057",
    "warning":        "#ff9f43",
    "info":           "#0ea5e9",
    "info_hover":     "#0284c7",
    "text_primary":   "#e8eaf6",
    "text_secondary": "#8b92b8",
    "border":         "#1e2240",
    "row_even":       "#13162b",
    "row_odd":        "#0f1223",
    "row_selected":   "#1a1f45",
    "entry_bg":       "#1a1f3a",
    "toast_bg":       "#1a1f3a",
    "glass_bg":       "#1a1f3a",
    "glass_border":   "#2d3561",
}

LIGHT = {
    "bg_dark":        "#f0f2ff",
    "bg_card":        "#ffffff",
    "bg_sidebar":     "#e8eaf6",
    "accent":         "#6c63ff",
    "accent_hover":   "#5a52d5",
    "accent2":        "#0284c7",
    "success":        "#009e76",
    "success_hover":  "#00815f",
    "danger":         "#e8294a",
    "danger_hover":   "#b51e38",
    "warning":        "#d97706",
    "info":           "#0284c7",
    "info_hover":     "#0369a1",
    "text_primary":   "#1e1b4b",
    "text_secondary": "#6b7280",
    "border":         "#c7d2fe",
    "row_even":       "#f5f3ff",
    "row_odd":        "#ffffff",
    "row_selected":   "#e0e7ff",
    "entry_bg":       "#f8f9ff",
    "toast_bg":       "#1e1b4b",
    "glass_bg":       "#f0f2ff",
    "glass_border":   "#c7d2fe",
}

C = dict(DARK)
IS_DARK = True


# ─────────────────────────────────────────────
#  Main App Builder
# ─────────────────────────────────────────────
def build_main(login_root: tk.Tk, current_user: str):
    """
    Build and display the main dashboard.
    login_root   – the hidden login window (shown again on logout).
    current_user – username of the logged-in user.
    """

    # ── Window ─────────────────────────────────────────────────────
    root = ctk.CTk()
    root.title("🎓  EduTrack – Student Management")
    root.geometry("1500x920")
    root.configure(fg_color=C["bg_dark"])
    root.state("zoomed")
    root.attributes("-alpha", 0.0)   # start invisible; fade in after splash

    # Centre on screen
    root.update_idletasks()
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f"1500x920+{(sw-1500)//2}+{(sh-920)//2}")

    # ── Database connection ─────────────────────────────────────────
    conn   = database.get_connection()
    cursor = conn.cursor()

    # ── Mutable state ───────────────────────────────────────────────
    mode_dark            = {"value": True}
    selected_photo_path  = {"value": ""}
    sidebar_collapsed    = {"value": False}
    # Keep references to chart widgets so we can rebuild them on theme switch
    chart_refs           = {"bar": None, "donut": None, "charts_frame": None}

    # ─────────────────────────────────────────────
    #  Stats helpers
    # ─────────────────────────────────────────────
    def get_stats():
        cursor.execute("SELECT COUNT(*) FROM students")
        total = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(DISTINCT course) FROM students")
        courses = cursor.fetchone()[0]
        today = utils.today_str()
        cursor.execute("SELECT COUNT(*) FROM attendance WHERE date=? AND status='Present'", (today,))
        present = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM attendance WHERE date=? AND status='Absent'", (today,))
        absent = cursor.fetchone()[0]
        return total, courses, present, absent

    def refresh_stats(animate_counters: bool = False):
        total, courses, present, absent = get_stats()
        if animate_counters:
            animate_stat_cards_entrance([
                (stat_total_val,   total),
                (stat_courses_val, courses),
                (stat_present_val, present),
                (stat_absent_val,  absent),
            ])
        else:
            stat_total_val.configure(text=str(total))
            stat_courses_val.configure(text=str(courses))
            stat_present_val.configure(text=str(present))
            stat_absent_val.configure(text=str(absent))

    # ─────────────────────────────────────────────
    #  Toast – now powered by ToastAnimator
    # ─────────────────────────────────────────────
    def show_toast(message: str, color=None, kind: str = "info"):
        # Map old colour-based calls to kind
        if color == C.get("success") or color == "#00c896" or color == "#009e76":
            kind = "success"
        elif color == C.get("danger") or color == "#ff4d6d" or color == "#e8294a":
            kind = "error"
        elif color == C.get("warning") or color == "#ff9f43":
            kind = "warning"
        else:
            kind = "info"
        ToastAnimator.show(root, message, kind=kind)

    # ─────────────────────────────────────────────
    #  Student table helpers
    # ─────────────────────────────────────────────
    def show_students(animated: bool = False):
        for row in student_table.get_children():
            student_table.delete(row)
        cursor.execute("SELECT id,name,age,gender,phone,email,address,course FROM students")
        rows = cursor.fetchall()
        for i, row in enumerate(rows):
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            item_id = student_table.insert("", "end", values=row, tags=(tag,))
            if animated and i < 12:   # animate only first visible rows
                student_table.after(
                    i * 30,
                    lambda iid=item_id, tg=tag: TableAnimator.flash_row(
                        student_table, iid, C["accent"] + "33", (tg,)
                    )
                )
        refresh_stats()

    def clear_fields():
        for e in [name_entry, age_entry, phone_entry, email_entry, address_entry]:
            try: e.delete(0, "end")
            except: pass
        gender_var.set("Select Gender")
        course_var.set("Select Course")
        selected_photo_path["value"] = ""
        photo_lbl.configure(text="No photo selected")

    def get_selected_values():
        sel = student_table.focus()
        return student_table.item(sel, "values") if sel else None

    # ─────────────────────────────────────────────
    #  CRUD operations
    # ─────────────────────────────────────────────
    def add_student():
        name    = name_entry.get().strip()
        age     = age_entry.get().strip()
        gender  = gender_var.get()
        phone   = phone_entry.get().strip()
        email   = email_entry.get().strip()
        address = address_entry.get().strip()
        course  = course_var.get()

        ok, msg = utils.validate_student_fields(name, age, gender, phone, email, address, course)
        if not ok:
            show_toast(f"⚠  {msg}", kind="warning")
            # Shake the first invalid-looking field
            for field, val in [(name_entry, name), (age_entry, age),
                                (phone_entry, phone), (email_entry, email)]:
                if not val:
                    FormAnimator.shake_widget(field)
                    break
            return

        cursor.execute(
            "INSERT INTO students (name,age,gender,phone,email,address,course,photo) VALUES (?,?,?,?,?,?,?,?)",
            (name, age, gender, phone, email, address, course, "")
        )
        conn.commit()
        student_id = cursor.lastrowid

        if selected_photo_path["value"]:
            dest = utils.save_photo(selected_photo_path["value"], student_id, database.ASSETS_DIR)
            if dest:
                cursor.execute("UPDATE students SET photo=? WHERE id=?", (dest, student_id))
                conn.commit()

        # Success flash on name entry
        FormAnimator.success_flash(name_entry, C["success"], C["entry_bg"])

        show_toast("✅  Student added successfully!", kind="success")
        show_students(animated=True)
        clear_fields()
        refresh_charts()

    def update_student():
        values = get_selected_values()
        if not values:
            show_toast("⚠  Please select a student first!", kind="warning")
            return

        student_id = values[0]
        name    = name_entry.get().strip()
        age     = age_entry.get().strip()
        gender  = gender_var.get()
        phone   = phone_entry.get().strip()
        email   = email_entry.get().strip()
        address = address_entry.get().strip()
        course  = course_var.get()

        ok, msg = utils.validate_student_fields(name, age, gender, phone, email, address, course)
        if not ok:
            show_toast(f"⚠  {msg}", kind="warning")
            return

        photo_path = ""
        if selected_photo_path["value"]:
            photo_path = utils.save_photo(selected_photo_path["value"], student_id, database.ASSETS_DIR)

        if photo_path:
            cursor.execute(
                "UPDATE students SET name=?,age=?,gender=?,phone=?,email=?,address=?,course=?,photo=? WHERE id=?",
                (name, age, gender, phone, email, address, course, photo_path, student_id)
            )
        else:
            cursor.execute(
                "UPDATE students SET name=?,age=?,gender=?,phone=?,email=?,address=?,course=? WHERE id=?",
                (name, age, gender, phone, email, address, course, student_id)
            )
        conn.commit()
        show_toast("✏️  Student updated successfully!", kind="info")
        show_students(animated=True)
        clear_fields()
        refresh_charts()

    def delete_student():
        values = get_selected_values()
        if not values:
            show_toast("⚠  Please select a student first!", kind="warning")
            return
        student_id   = values[0]
        student_name = values[1]
        if messagebox.askyesno(
            "Confirm Delete",
            f"Permanently delete '{student_name}'?\nThis cannot be undone.",
            icon="warning"
        ):
            cursor.execute("DELETE FROM students WHERE id=?", (student_id,))
            conn.commit()
            show_toast("🗑️  Student deleted.", kind="error")
            show_students(animated=True)
            clear_fields()
            refresh_charts()

    def select_student(event=None):
        values = get_selected_values()
        if values:
            clear_fields()
            name_entry.insert(0, values[1])
            age_entry.insert(0, values[2])
            gender_var.set(values[3])
            phone_entry.insert(0, values[4])
            email_entry.insert(0, values[5])
            address_entry.insert(0, values[6])
            course_var.set(values[7])

    # ─────────────────────────────────────────────
    #  Search
    # ─────────────────────────────────────────────
    def search_student(event=None):
        text  = search_entry.get().strip()
        field = search_field_var.get()

        for row in student_table.get_children():
            student_table.delete(row)

        like = f"%{text}%"
        if field == "All Fields":
            cursor.execute(
                """SELECT id,name,age,gender,phone,email,address,course FROM students
                   WHERE name LIKE ? OR course LIKE ? OR phone LIKE ?
                      OR email LIKE ? OR gender LIKE ?""",
                (like, like, like, like, like)
            )
        elif field == "Name":
            cursor.execute(
                "SELECT id,name,age,gender,phone,email,address,course FROM students WHERE name LIKE ?",
                (like,))
        elif field == "Course":
            cursor.execute(
                "SELECT id,name,age,gender,phone,email,address,course FROM students WHERE course LIKE ?",
                (like,))
        elif field == "Phone":
            cursor.execute(
                "SELECT id,name,age,gender,phone,email,address,course FROM students WHERE phone LIKE ?",
                (like,))
        elif field == "Email":
            cursor.execute(
                "SELECT id,name,age,gender,phone,email,address,course FROM students WHERE email LIKE ?",
                (like,))
        elif field == "Gender":
            cursor.execute(
                "SELECT id,name,age,gender,phone,email,address,course FROM students WHERE gender LIKE ?",
                (like,))

        for i, row in enumerate(cursor.fetchall()):
            tag = "evenrow" if i % 2 == 0 else "oddrow"
            student_table.insert("", "end", values=row, tags=(tag,))

    # ─────────────────────────────────────────────
    #  Attendance
    # ─────────────────────────────────────────────
    def mark_attendance(status):
        values = get_selected_values()
        if not values:
            show_toast("⚠  Please select a student first!", kind="warning")
            return

        student_name = values[1]
        today        = utils.today_str()

        cursor.execute(
            "SELECT status FROM attendance WHERE student_name=? AND date=?",
            (student_name, today)
        )
        existing = cursor.fetchone()
        if existing:
            show_toast(
                f"⚠  {student_name} already marked '{existing[0]}' today!",
                kind="warning"
            )
            return

        cursor.execute(
            "INSERT INTO attendance (student_name, date, status) VALUES (?,?,?)",
            (student_name, today, status)
        )
        conn.commit()

        # Animated mark overlay
        color = C["success"] if status == "Present" else C["danger"]
        AttendanceAnimator.show_mark(root, status, color)

        icon  = "✅" if status == "Present" else "❌"
        kind  = "success" if status == "Present" else "error"
        show_toast(f"{icon}  {student_name} marked as {status}", kind=kind)
        refresh_stats()

    def update_attendance(status):
        values = get_selected_values()
        if not values:
            show_toast("⚠  Please select a student first!", kind="warning")
            return
        student_name = values[1]
        today        = utils.today_str()
        cursor.execute(
            """INSERT INTO attendance (student_name, date, status) VALUES (?,?,?)
               ON CONFLICT(student_name, date) DO UPDATE SET status=excluded.status""",
            (student_name, today, status)
        )
        conn.commit()
        color = C["success"] if status == "Present" else C["danger"]
        AttendanceAnimator.show_mark(root, status, color)
        icon  = "✅" if status == "Present" else "❌"
        kind  = "success" if status == "Present" else "error"
        show_toast(f"{icon}  Attendance updated → {status}", kind=kind)
        refresh_stats()

    def show_attendance_window():
        aw = ctk.CTkToplevel(root)
        aw.title("📋  Attendance Records")
        aw.geometry("820x560")
        aw.configure(fg_color=C["bg_dark"])
        aw.grab_set()
        aw.resizable(True, True)
        aw.attributes("-alpha", 0.0)

        # Animated open
        WindowAnimator.slide_in_from_bottom(aw, distance=30, duration_ms=320)

        ctk.CTkLabel(
            aw, text="📋  Attendance Records",
            font=("Georgia", 22, "bold"), text_color=C["accent2"]
        ).pack(pady=18)

        fbar = ctk.CTkFrame(aw, fg_color="transparent")
        fbar.pack(fill="x", padx=20, pady=(0, 10))

        att_search_var = tk.StringVar()
        att_entry = ctk.CTkEntry(
            fbar, textvariable=att_search_var,
            placeholder_text="Filter by student name…",
            width=260, height=36, corner_radius=8,
            fg_color=C["entry_bg"], border_color=C["border"],
            text_color=C["text_primary"],
            placeholder_text_color=C["text_secondary"]
        )
        att_entry.pack(side="left")
        FormAnimator.bind_focus_glow(att_entry, C["accent"], C["border"])

        def load_att(name_filter=""):
            for row in att_tree.get_children():
                att_tree.delete(row)
            like = f"%{name_filter}%"
            cursor.execute(
                "SELECT * FROM attendance WHERE student_name LIKE ? ORDER BY date DESC",
                (like,)
            )
            for row in cursor.fetchall():
                att_tree.insert("", "end", values=row, tags=(row[3],))

        att_entry.bind("<KeyRelease>", lambda e: load_att(att_search_var.get()))

        refresh_btn = ctk.CTkButton(
            fbar, text="Refresh", width=80, height=36,
            fg_color=C["accent"], hover_color=C["accent_hover"],
            font=("Segoe UI", 11, "bold"), corner_radius=8,
            command=lambda: load_att(att_search_var.get())
        )
        refresh_btn.pack(side="left", padx=10)
        ButtonAnimator.bind_click_flash(refresh_btn, "#ffffff", C["accent"])

        style2 = ttk.Style()
        style2.theme_use("default")
        style2.configure("Att.Treeview",
            background=C["bg_card"], foreground=C["text_primary"],
            rowheight=34, fieldbackground=C["bg_card"],
            font=("Consolas", 11)
        )
        style2.configure("Att.Treeview.Heading",
            background=C["accent"], foreground="white",
            font=("Segoe UI", 11, "bold"), relief="flat"
        )
        style2.map("Att.Treeview", background=[("selected", C["row_selected"])])

        frame2 = ctk.CTkFrame(aw, fg_color=C["bg_card"], corner_radius=12)
        frame2.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        att_tree = ttk.Treeview(
            frame2,
            columns=("ID", "Student", "Date", "Status"),
            show="headings", style="Att.Treeview"
        )
        for col, w in [("ID", 60), ("Student", 260), ("Date", 160), ("Status", 120)]:
            att_tree.heading(col, text=col)
            att_tree.column(col, width=w, anchor="center")

        att_tree.tag_configure("Present", foreground=C["success"])
        att_tree.tag_configure("Absent",  foreground=C["danger"])

        # Row hover effect
        def att_hover(event):
            row = att_tree.identify_row(event.y)
            if row:
                att_tree.tk.call(att_tree, "tag", "add", "hover", row)

        att_tree.bind("<Motion>", att_hover)
        att_tree.tag_configure("hover", background=C["row_selected"])

        sb = ttk.Scrollbar(frame2, orient="vertical", command=att_tree.yview)
        att_tree.configure(yscrollcommand=sb.set)
        att_tree.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        sb.pack(side="right", fill="y", pady=10)

        load_att()

    # ─────────────────────────────────────────────
    #  Photo upload
    # ─────────────────────────────────────────────
    def choose_photo():
        path = filedialog.askopenfilename(
            title="Select Student Photo",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.gif *.bmp"), ("All files", "*.*")]
        )
        if path:
            selected_photo_path["value"] = path
            fname = os.path.basename(path)
            photo_lbl.configure(text=f"📷 {fname[:28]}")

    # ─────────────────────────────────────────────
    #  Excel Export / Import (with LoadingOverlay)
    # ─────────────────────────────────────────────
    def export_excel():
        cursor.execute("SELECT id,name,age,gender,phone,email,address,course,photo FROM students")
        rows = cursor.fetchall()
        if not rows:
            show_toast("⚠  No students to export!", kind="warning")
            return
        filepath = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel file", "*.xlsx")],
            title="Save Student Records"
        )
        if not filepath:
            return

        overlay = LoadingOverlay(root, C["bg_dark"], C["accent"], "Exporting to Excel…")

        def do_export():
            ok, msg = utils.export_to_excel(rows, filepath)
            root.after(800, lambda: (
                overlay.dismiss(),
                root.after(300, lambda: show_toast(
                    ("✅  " if ok else "❌  ") + msg.split("\n")[0],
                    kind="success" if ok else "error"
                ))
            ))

        threading.Thread(target=do_export, daemon=True).start()

    def import_excel():
        filepath = filedialog.askopenfilename(
            filetypes=[("Excel file", "*.xlsx")],
            title="Import Student Records"
        )
        if not filepath:
            return
        ok, students, msg = utils.import_from_excel(filepath)
        if not students:
            show_toast(f"❌  {msg}", kind="error")
            return
        confirm = messagebox.askyesno(
            "Import Confirmation",
            f"Import {len(students)} students from Excel?\n\n{msg}"
        )
        if not confirm:
            return

        overlay = LoadingOverlay(root, C["bg_dark"], C["accent"], f"Importing {len(students)} students…")

        def do_import():
            for s in students:
                cursor.execute(
                    "INSERT INTO students (name,age,gender,phone,email,address,course,photo) VALUES (?,?,?,?,?,?,?,?)",
                    (*s, "")
                )
            conn.commit()
            root.after(600, lambda: (
                overlay.dismiss(),
                root.after(300, lambda: (
                    show_toast(f"✅  Imported {len(students)} students!", kind="success"),
                    show_students(animated=True),
                    refresh_charts()
                ))
            ))

        threading.Thread(target=do_import, daemon=True).start()

    # ─────────────────────────────────────────────
    #  Dark / Light mode toggle  (animated)
    # ─────────────────────────────────────────────
    def toggle_mode():
        global C, IS_DARK
        IS_DARK = not IS_DARK
        new_palette = DARK if IS_DARK else LIGHT
        C.update(new_palette)

        # Rotate icon on button
        mode_label = "☀️  Light Mode" if IS_DARK else "🌙  Dark Mode"

        # Flash overlay transition
        ThemeAnimator.crossfade_overlay(root, {}, C, 400, on_complete=lambda: None)

        mode_btn.configure(text=mode_label)
        ctk.set_appearance_mode("dark" if IS_DARK else "light")
        root.configure(fg_color=C["bg_dark"])

        # Refresh table row colours
        student_table.tag_configure("evenrow", background=C["row_even"])
        student_table.tag_configure("oddrow",  background=C["row_odd"])
        show_students()
        refresh_stats()
        refresh_charts()

    # ─────────────────────────────────────────────
    #  Charts refresh
    # ─────────────────────────────────────────────
    def refresh_charts():
        if chart_refs["charts_frame"] is None:
            return
        frame = chart_refs["charts_frame"]

        # Destroy old charts
        for child in frame.winfo_children():
            try: child.destroy()
            except: pass

        # Course distribution (bar chart)
        cursor.execute(
            "SELECT course, COUNT(*) FROM students GROUP BY course ORDER BY COUNT(*) DESC LIMIT 6"
        )
        course_data = dict(cursor.fetchall())

        bar_frame = ctk.CTkFrame(frame, fg_color=C["bg_card"], corner_radius=12,
                                  border_width=1, border_color=C["border"])
        bar_frame.pack(side="left", fill="both", expand=True, padx=(0, 8))

        ctk.CTkLabel(bar_frame, text="📊  Students by Course",
                     font=("Georgia", 12, "bold"),
                     text_color=C["accent2"]).pack(pady=(10, 4))

        bar = AnimatedChart.bar_chart(
            bar_frame, course_data,
            width=340, height=160,
            accent=C["accent"],
            bg=C["bg_card"],
            text_color=C["text_primary"],
            animate_duration=700
        )
        bar.pack(padx=10, pady=(0, 10))

        # Attendance today (donut)
        today = utils.today_str()
        cursor.execute("SELECT COUNT(*) FROM attendance WHERE date=? AND status='Present'", (today,))
        present = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM attendance WHERE date=? AND status='Absent'", (today,))
        absent  = cursor.fetchone()[0]

        att_data = {}
        if present: att_data["Present"] = present
        if absent:  att_data["Absent"]  = absent
        if not att_data: att_data = {"No Records": 1}

        donut_frame = ctk.CTkFrame(frame, fg_color=C["bg_card"], corner_radius=12,
                                    border_width=1, border_color=C["border"])
        donut_frame.pack(side="left", fill="y", padx=(8, 0))

        ctk.CTkLabel(donut_frame, text="🟢  Today's Attendance",
                     font=("Georgia", 12, "bold"),
                     text_color=C["accent2"]).pack(pady=(10, 4))

        donut = AnimatedChart.donut_chart(
            donut_frame, att_data,
            size=160,
            bg=C["bg_card"],
            text_color=C["text_primary"],
            animate_duration=800
        )
        donut.pack(padx=16, pady=(0, 10))

        chart_refs["bar"]   = bar
        chart_refs["donut"] = donut

    # ─────────────────────────────────────────────
    #  Sidebar collapse toggle
    # ─────────────────────────────────────────────
    def toggle_sidebar():
        if sidebar_collapsed["value"]:
            # Expand
            SidebarAnimator.expand(sidebar, 230, 56, 320,
                                    on_complete=lambda: [
                                        logo_text_lbl.pack(),
                                        sidebar_text_items_show()
                                    ])
            sidebar_collapsed["value"] = False
            collapse_btn.configure(text="◀")
        else:
            # Collapse – hide text, then animate
            sidebar_text_items_hide()
            SidebarAnimator.collapse(sidebar, 230, 56, 320)
            sidebar_collapsed["value"] = True
            collapse_btn.configure(text="▶")

    def sidebar_text_items_hide():
        for w in sidebar_text_widgets:
            try: w.pack_forget()
            except: pass

    def sidebar_text_items_show():
        # Re-pack in order
        for w in sidebar_text_widgets:
            try: w.pack()
            except: pass

    sidebar_text_widgets = []   # populated below

    # ─────────────────────────────────────────────
    #  Logout
    # ─────────────────────────────────────────────
    def logout():
        if messagebox.askyesno("Logout", "Are you sure you want to log out?"):
            def do_close():
                conn.close()
                root.destroy()
                login_root.deiconify()
            WindowAnimator.fade_out(root, 300, do_close)

    def on_close():
        def do_close():
            conn.close()
            root.destroy()
            login_root.deiconify()
        WindowAnimator.fade_out(root, 250, do_close)

    root.protocol("WM_DELETE_WINDOW", on_close)

    # ═══════════════════════════════════════════════
    #  LAYOUT
    # ═══════════════════════════════════════════════

    # ── Sidebar ──────────────────────────────────────────────────────
    sidebar = ctk.CTkFrame(root, width=230, corner_radius=0, fg_color=C["bg_sidebar"])
    sidebar.pack(side="left", fill="y")
    sidebar.pack_propagate(False)

    # Collapse button at top
    collapse_btn = ctk.CTkButton(
        sidebar, text="◀", width=28, height=28,
        fg_color="transparent", hover_color=C["border"],
        font=("Segoe UI", 14), corner_radius=6,
        command=toggle_sidebar
    )
    collapse_btn.pack(anchor="e", padx=6, pady=(8, 0))

    # Logo
    logo_f = ctk.CTkFrame(sidebar, fg_color="transparent")
    logo_f.pack(pady=(10, 4), padx=10)
    ctk.CTkLabel(logo_f, text="🎓", font=("Segoe UI", 40)).pack()
    logo_text_lbl = ctk.CTkLabel(
        logo_f, text="EduTrack",
        font=("Georgia", 22, "bold"), text_color=C["accent2"]
    )
    logo_text_lbl.pack()
    sub_lbl = ctk.CTkLabel(
        logo_f, text="Student Management",
        font=("Segoe UI", 10), text_color=C["text_secondary"]
    )
    sub_lbl.pack()
    sidebar_text_widgets.extend([logo_text_lbl, sub_lbl])

    sep1 = ctk.CTkFrame(sidebar, height=1, fg_color=C["border"])
    sep1.pack(fill="x", padx=18, pady=8)

    user_lbl = ctk.CTkLabel(
        sidebar, text=f"👤  {current_user}",
        font=("Segoe UI", 11, "bold"), text_color=C["accent2"]
    )
    user_lbl.pack(pady=(4, 2))
    role_lbl = ctk.CTkLabel(
        sidebar, text="Administrator",
        font=("Segoe UI", 9), text_color=C["text_secondary"]
    )
    role_lbl.pack(pady=(0, 10))
    sidebar_text_widgets.extend([user_lbl, role_lbl])

    sep2 = ctk.CTkFrame(sidebar, height=1, fg_color=C["border"])
    sep2.pack(fill="x", padx=18, pady=4)

    nav_section_lbl = ctk.CTkLabel(
        sidebar, text="QUICK ACTIONS",
        font=("Segoe UI", 9, "bold"),
        text_color=C["text_secondary"]
    )
    nav_section_lbl.pack(anchor="w", padx=22, pady=(8, 2))
    sidebar_text_widgets.append(nav_section_lbl)

    # Nav item builder with animated hover
    nav_item_refs = []   # (frame, inner, [children]) for hover binding

    def nav_btn(icon, text, cmd=None):
        f = ctk.CTkFrame(sidebar, fg_color="transparent", cursor="hand2")
        f.pack(fill="x", padx=10, pady=2)
        inner = ctk.CTkFrame(f, fg_color="transparent", corner_radius=10)
        inner.pack(fill="x")
        ic = ctk.CTkLabel(inner, text=icon, font=("Segoe UI", 14), width=28)
        ic.pack(side="left", padx=(12, 6), pady=9)
        lb = ctk.CTkLabel(inner, text=text, font=("Segoe UI", 12),
                           text_color=C["text_primary"])
        lb.pack(side="left", pady=9)

        # Animated hover: smooth bg colour transition
        def on_enter(e):
            animate(inner, 160,
                    lambda t: inner.configure(
                        fg_color=lerp_color(C["bg_sidebar"], C["border"], t)),
                    Easing.ease_out_cubic)
            # Slight icon enlarge
            try: ic.configure(font=("Segoe UI", 16))
            except: pass

        def on_leave(e):
            animate(inner, 200,
                    lambda t: inner.configure(
                        fg_color=lerp_color(C["border"], C["bg_sidebar"], t)),
                    Easing.ease_out_cubic)
            try: ic.configure(font=("Segoe UI", 14))
            except: pass

        def on_click(e):
            # Brief press flash
            inner.configure(fg_color=C["accent"] + "40")
            inner.after(150, lambda: inner.configure(fg_color=C["border"]))
            if cmd: root.after(100, cmd)

        for w in [f, inner, ic, lb]:
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", on_leave)
            w.bind("<Button-1>", on_click)

        nav_item_refs.append((f, inner, [ic, lb]))
        return lb

    nav_btn("📋", "Attendance",    show_attendance_window)
    nav_btn("📤", "Export Excel",  export_excel)
    nav_btn("📥", "Import Excel",  import_excel)

    sep3 = ctk.CTkFrame(sidebar, height=1, fg_color=C["border"])
    sep3.pack(fill="x", padx=18, pady=12)

    date_lbl = ctk.CTkLabel(
        sidebar, text=f"📅  {date.today().strftime('%d %b %Y')}",
        font=("Segoe UI", 11), text_color=C["text_secondary"]
    )
    date_lbl.pack(pady=4)
    sidebar_text_widgets.append(date_lbl)

    # Mode toggle with glow pulse
    mode_btn = ctk.CTkButton(
        sidebar, text="☀️  Light Mode",
        width=186, height=38,
        fg_color=C["border"], hover_color=C["accent"],
        font=("Segoe UI", 12), corner_radius=10,
        command=toggle_mode
    )
    mode_btn.pack(pady=6)
    ButtonAnimator.bind_click_flash(mode_btn, C["accent2"], C["border"])

    # Logout with animated hover
    logout_btn = ctk.CTkButton(
        sidebar, text="⏻  Logout",
        width=186, height=42,
        fg_color=C["danger"], hover_color=C["danger_hover"],
        font=("Segoe UI", 13, "bold"), corner_radius=10,
        command=logout
    )
    logout_btn.pack(side="bottom", pady=24)
    ButtonAnimator.bind_click_flash(logout_btn, "#ff8fa3", C["danger"])

    # ── Main panel ─────────────────────────────────────────────────────
    main_frame = ctk.CTkFrame(root, fg_color=C["bg_dark"], corner_radius=0)
    main_frame.pack(side="right", fill="both", expand=True)

    # ── Header bar ─────────────────────────────────────────────────────
    header_bar = ctk.CTkFrame(main_frame, height=68, fg_color=C["bg_card"], corner_radius=0)
    header_bar.pack(fill="x")
    header_bar.pack_propagate(False)

    ctk.CTkLabel(
        header_bar, text="Student Management",
        font=("Georgia", 22, "bold"), text_color=C["text_primary"]
    ).pack(side="left", padx=28, pady=14)

    ctk.CTkLabel(
        header_bar, text="Manage students · Track attendance · Generate reports",
        font=("Segoe UI", 11), text_color=C["text_secondary"]
    ).pack(side="left", pady=22)

    # ── Stats cards ────────────────────────────────────────────────────
    stats_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
    stats_frame.pack(fill="x", padx=22, pady=14)

    def stat_card(parent, icon, label, color):
        card = ctk.CTkFrame(parent, fg_color=C["bg_card"], corner_radius=14,
                             border_width=1, border_color=C["border"])
        card.pack(side="left", expand=True, fill="x", padx=5)

        # Hover: glow border
        def card_enter(e):
            animate(card, 200,
                    lambda t: card.configure(
                        border_color=lerp_color(C["border"], color, t)),
                    Easing.ease_out_cubic)
        def card_leave(e):
            animate(card, 300,
                    lambda t: card.configure(
                        border_color=lerp_color(color, C["border"], t)),
                    Easing.ease_out_cubic)
        card.bind("<Enter>", card_enter)
        card.bind("<Leave>", card_leave)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(14, 4))

        ic_f = ctk.CTkFrame(top, fg_color=color, width=42, height=42, corner_radius=10)
        ic_f.pack(side="left")
        ic_f.pack_propagate(False)
        ctk.CTkLabel(ic_f, text=icon, font=("Segoe UI", 18)).pack(expand=True)

        val_lbl = ctk.CTkLabel(top, text="0", font=("Georgia", 28, "bold"),
                                text_color=color)
        val_lbl.pack(side="right")
        ctk.CTkLabel(card, text=label, font=("Segoe UI", 11),
                     text_color=C["text_secondary"]).pack(anchor="w", padx=14, pady=(0, 14))
        return val_lbl

    stat_total_val   = stat_card(stats_frame, "👨‍🎓", "Total Students",   C["accent"])
    stat_courses_val = stat_card(stats_frame, "📚",  "Courses Enrolled", C["accent2"])
    stat_present_val = stat_card(stats_frame, "✅",  "Present Today",    C["success"])
    stat_absent_val  = stat_card(stats_frame, "❌",  "Absent Today",     C["danger"])

    # ── Charts row ─────────────────────────────────────────────────────
    charts_container = ctk.CTkFrame(main_frame, fg_color="transparent")
    charts_container.pack(fill="x", padx=22, pady=(0, 8))
    chart_refs["charts_frame"] = charts_container

    # ── Content area ───────────────────────────────────────────────────
    content = ctk.CTkFrame(main_frame, fg_color="transparent")
    content.pack(fill="both", expand=True, padx=22, pady=(0, 14))

    # ═══════════════════════════════════════
    #  LEFT: Form Panel
    # ═══════════════════════════════════════
    form_panel = ctk.CTkFrame(
        content, width=290, fg_color=C["bg_card"],
        corner_radius=16, border_width=1, border_color=C["border"]
    )
    form_panel.pack(side="left", fill="y", padx=(0, 12))
    form_panel.pack_propagate(False)

    ctk.CTkLabel(
        form_panel, text="Student Details",
        font=("Georgia", 15, "bold"), text_color=C["accent2"]
    ).pack(pady=(16, 2))

    ctk.CTkFrame(form_panel, height=1, fg_color=C["border"]).pack(fill="x", padx=18, pady=6)

    scroll_form = ctk.CTkScrollableFrame(
        form_panel, fg_color="transparent",
        scrollbar_button_color=C["border"]
    )
    scroll_form.pack(fill="both", expand=True, padx=8)

    # ── Form helpers ──────────────────────────────────────────────────
    def mk_label(text):
        ctk.CTkLabel(
            scroll_form, text=text,
            font=("Segoe UI", 10, "bold"),
            text_color=C["text_secondary"], anchor="w"
        ).pack(anchor="w", padx=4, pady=(6, 1))

    def mk_entry(ph):
        e = ctk.CTkEntry(
            scroll_form, placeholder_text=ph,
            width=258, height=36, corner_radius=8,
            fg_color=C["entry_bg"], border_color=C["border"],
            text_color=C["text_primary"],
            placeholder_text_color=C["text_secondary"],
            font=("Segoe UI", 12)
        )
        e.pack(pady=3)
        # Animated focus glow
        FormAnimator.bind_focus_glow(e, C["accent"], C["border"])
        return e

    def mk_dropdown(var, values):
        m = ctk.CTkOptionMenu(
            scroll_form, variable=var, values=values,
            width=258, height=36, corner_radius=8,
            fg_color=C["entry_bg"],
            button_color=C["accent"], button_hover_color=C["accent_hover"],
            dropdown_fg_color=C["bg_card"],
            dropdown_text_color=C["text_primary"],
            font=("Segoe UI", 12)
        )
        m.pack(pady=3)
        return m

    def mk_btn(text, color, hover, cmd, icon=""):
        label = f"{icon}  {text}" if icon else text
        b = ctk.CTkButton(
            scroll_form, text=label,
            width=258, height=38,
            fg_color=color, hover_color=hover,
            font=("Segoe UI", 11, "bold"), corner_radius=10,
            command=cmd
        )
        b.pack(pady=3)
        ButtonAnimator.bind_click_flash(b, "#ffffff44", color)
        return b

    # ── Fields ────────────────────────────────────────────────────────
    mk_label("Full Name *")
    name_entry = mk_entry("e.g. Rithik Sharma")

    mk_label("Age *")
    age_entry = mk_entry("e.g. 20")

    mk_label("Gender *")
    gender_var = ctk.StringVar(value="Select Gender")
    mk_dropdown(gender_var, ["Male", "Female", "Other"])

    mk_label("Phone *")
    phone_entry = mk_entry("e.g. 9876543210")

    mk_label("Email *")
    email_entry = mk_entry("e.g. student@example.com")

    mk_label("Address *")
    address_entry = mk_entry("e.g. 12 MG Road, Chennai")

    mk_label("Course *")
    course_var = ctk.StringVar(value="Select Course")
    mk_dropdown(course_var, [
        "Computer Science", "Mathematics", "Physics", "Chemistry",
        "Biology", "Engineering", "Business", "Medicine", "Arts", "Law"
    ])

    mk_label("Photo (optional)")
    photo_lbl = ctk.CTkLabel(
        scroll_form, text="No photo selected",
        font=("Segoe UI", 9), text_color=C["text_secondary"]
    )
    photo_lbl.pack(anchor="w", padx=4)
    ctk.CTkButton(
        scroll_form, text="📷  Choose Photo",
        width=258, height=34, corner_radius=8,
        fg_color=C["border"], hover_color=C["accent"],
        font=("Segoe UI", 11), command=choose_photo
    ).pack(pady=(2, 6))

    ctk.CTkFrame(scroll_form, height=1, fg_color=C["border"]).pack(fill="x", pady=8)

    # Action buttons
    add_btn = mk_btn("Add Student",    C["accent"],  C["accent_hover"],  add_student,    "➕")
    mk_btn("Update Student", C["info"],    C["info_hover"],    update_student, "✏️")
    mk_btn("Delete Student", C["danger"],  C["danger_hover"],  delete_student, "🗑️")
    mk_btn("Clear Fields",   C["border"],  C["accent"],        clear_fields,   "🔄")

    # Glow pulse on primary Add button
    ButtonAnimator.glow_pulse_loop(add_btn, C["accent"], C["accent2"])

    ctk.CTkFrame(scroll_form, height=1, fg_color=C["border"]).pack(fill="x", pady=8)

    ctk.CTkLabel(
        scroll_form, text="Mark Attendance",
        font=("Georgia", 13, "bold"), text_color=C["accent2"]
    ).pack(pady=(2, 6))

    present_btn = ctk.CTkButton(
        scroll_form, text="✅  Mark Present",
        width=258, height=42, corner_radius=10,
        fg_color=C["success"], hover_color=C["success_hover"],
        font=("Segoe UI", 12, "bold"),
        command=lambda: mark_attendance("Present")
    )
    present_btn.pack(pady=3)
    ButtonAnimator.bind_click_flash(present_btn, "#a0ffd6", C["success"])

    absent_btn = ctk.CTkButton(
        scroll_form, text="❌  Mark Absent",
        width=258, height=42, corner_radius=10,
        fg_color=C["danger"], hover_color=C["danger_hover"],
        font=("Segoe UI", 12, "bold"),
        command=lambda: mark_attendance("Absent")
    )
    absent_btn.pack(pady=3)
    ButtonAnimator.bind_click_flash(absent_btn, "#ffaabb", C["danger"])

    ctk.CTkButton(
        scroll_form, text="🔄  Update Today's Mark",
        width=258, height=36, corner_radius=10,
        fg_color=C["border"], hover_color=C["warning"],
        font=("Segoe UI", 11),
        command=lambda: update_attendance(
            "Present" if messagebox.askyesno(
                "Update Attendance", "Mark as Present?\nChoose No for Absent."
            ) else "Absent"
        )
    ).pack(pady=3)

    ctk.CTkButton(
        scroll_form, text="📋  View All Attendance",
        width=258, height=36, corner_radius=10,
        fg_color=C["info"], hover_color=C["info_hover"],
        font=("Segoe UI", 11, "bold"),
        command=show_attendance_window
    ).pack(pady=(3, 12))

    # ═══════════════════════════════════════
    #  RIGHT: Table + Search
    # ═══════════════════════════════════════
    right_panel = ctk.CTkFrame(
        content, fg_color=C["bg_card"],
        corner_radius=16, border_width=1, border_color=C["border"]
    )
    right_panel.pack(side="right", fill="both", expand=True)

    search_bar = ctk.CTkFrame(right_panel, fg_color="transparent")
    search_bar.pack(fill="x", padx=18, pady=14)

    ctk.CTkLabel(
        search_bar, text="Students List",
        font=("Georgia", 16, "bold"), text_color=C["text_primary"]
    ).pack(side="left")

    search_field_var = ctk.StringVar(value="All Fields")
    ctk.CTkOptionMenu(
        search_bar, variable=search_field_var,
        values=["All Fields", "Name", "Course", "Phone", "Email", "Gender"],
        width=120, height=36, corner_radius=8,
        fg_color=C["entry_bg"], button_color=C["accent"],
        button_hover_color=C["accent_hover"],
        dropdown_fg_color=C["bg_card"],
        dropdown_text_color=C["text_primary"],
        font=("Segoe UI", 11)
    ).pack(side="right", padx=(5, 0))

    ctk.CTkButton(
        search_bar, text="Show All",
        width=88, height=36,
        fg_color=C["border"], hover_color=C["accent"],
        font=("Segoe UI", 11), corner_radius=8,
        command=show_students
    ).pack(side="right", padx=5)

    search_btn = ctk.CTkButton(
        search_bar, text="Search",
        width=88, height=36,
        fg_color=C["accent"], hover_color=C["accent_hover"],
        font=("Segoe UI", 11, "bold"), corner_radius=8,
        command=search_student
    )
    search_btn.pack(side="right", padx=0)
    ButtonAnimator.bind_click_flash(search_btn, C["accent2"], C["accent"])

    search_entry = ctk.CTkEntry(
        search_bar,
        placeholder_text="🔍  Search students…",
        width=240, height=36, corner_radius=8,
        fg_color=C["entry_bg"], border_color=C["border"],
        text_color=C["text_primary"],
        placeholder_text_color=C["text_secondary"],
        font=("Segoe UI", 12)
    )
    search_entry.pack(side="right", padx=8)
    search_entry.bind("<KeyRelease>", search_student)

    # Animated search focus
    FormAnimator.bind_focus_glow(search_entry, C["accent2"], C["border"])

    # ── Table styling ─────────────────────────────────────────────────
    style = ttk.Style()
    style.theme_use("default")
    style.configure("Custom.Treeview",
        background=C["bg_card"],
        foreground=C["text_primary"],
        rowheight=38,
        fieldbackground=C["bg_card"],
        bordercolor=C["border"],
        borderwidth=0,
        font=("Consolas", 11)
    )
    style.configure("Custom.Treeview.Heading",
        background=C["accent"],
        foreground="white",
        font=("Segoe UI", 11, "bold"),
        relief="flat", padding=8
    )
    style.map("Custom.Treeview",
        background=[("selected", C["row_selected"])],
        foreground=[("selected", C["accent2"])]
    )

    table_frame = ctk.CTkFrame(right_panel, fg_color="transparent")
    table_frame.pack(fill="both", expand=True, padx=14, pady=(0, 14))

    student_table = ttk.Treeview(
        table_frame,
        columns=("ID", "Name", "Age", "Gender", "Phone", "Email", "Address", "Course"),
        show="headings", style="Custom.Treeview"
    )

    for col, w, anch in [
        ("ID",      50,  "center"),
        ("Name",   145,  "w"),
        ("Age",     50,  "center"),
        ("Gender",  80,  "center"),
        ("Phone",  130,  "center"),
        ("Email",  195,  "w"),
        ("Address",145,  "w"),
        ("Course", 130,  "center"),
    ]:
        student_table.heading(col, text=col)
        student_table.column(col, width=w, anchor=anch)

    student_table.tag_configure("evenrow", background=C["row_even"])
    student_table.tag_configure("oddrow",  background=C["row_odd"])

    # Row hover effect
    _hovered_row = {"id": None}
    def table_motion(event):
        row = student_table.identify_row(event.y)
        if row != _hovered_row["id"]:
            if _hovered_row["id"]:
                try:
                    cur_tags = student_table.item(_hovered_row["id"], "tags")
                    tags_clean = tuple(t for t in cur_tags if t != "hover")
                    student_table.item(_hovered_row["id"], tags=tags_clean)
                except:
                    pass
            if row:
                try:
                    cur_tags = student_table.item(row, "tags")
                    student_table.item(row, tags=cur_tags + ("hover",))
                except:
                    pass
            _hovered_row["id"] = row

    student_table.tag_configure("hover", background=C["row_selected"])
    student_table.bind("<Motion>", table_motion)
    student_table.bind("<Leave>", lambda e: setattr(_hovered_row, "id", None))

    vsb = ttk.Scrollbar(table_frame, orient="vertical",   command=student_table.yview)
    hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=student_table.xview)
    student_table.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

    student_table.pack(side="left", fill="both", expand=True)
    vsb.pack(side="right",  fill="y")
    hsb.pack(side="bottom", fill="x")

    student_table.bind("<ButtonRelease-1>", select_student)

    # ═══════════════════════════════════════
    #  STARTUP SEQUENCE
    # ═══════════════════════════════════════
    def on_splash_done():
        """Called after splash screen closes – reveal dashboard with fade + counter animation."""
        root.deiconify()
        WindowAnimator.fade_in(root, 500)

        # Load data
        show_students()
        refresh_charts()

        # Staggered counter animation on stat cards
        total, courses, present, absent = get_stats()
        root.after(600, lambda: animate_stat_cards_entrance([
            (stat_total_val,   total),
            (stat_courses_val, courses),
            (stat_present_val, present),
            (stat_absent_val,  absent),
        ], delay_between_ms=100))

    # Show splash, then reveal dashboard
    SplashScreen.show(
        root,
        accent=C["accent"],
        bg=C["bg_dark"],
        on_complete=on_splash_done,
        duration_ms=2400
    )

    root.mainloop()
