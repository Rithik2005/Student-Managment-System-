"""
utils.py – Validation helpers, Excel I/O, and utility functions.
"""

import re
import os
import shutil
import hashlib
from datetime import datetime


# ─────────────────────────────────────────────
#  Input Validators
# ─────────────────────────────────────────────

def validate_name(name: str) -> tuple[bool, str]:
    """Name must be non-empty. Allows letters, digits, spaces, dots, hyphens, apostrophes."""
    name = name.strip()
    if not name:
        return False, "Name cannot be empty."
    if not re.match(r"^[A-Za-z0-9\s\.\-']+$", name):
        return False, "Name contains invalid characters."
    return True, ""


def validate_age(age: str) -> tuple[bool, str]:
    """Age must be an integer between 5 and 100."""
    age = age.strip()
    if not age:
        return False, "Age cannot be empty."
    if not age.isdigit():
        return False, "Age must be a numeric value."
    age_int = int(age)
    if age_int < 5 or age_int > 100:
        return False, "Age must be between 5 and 100."
    return True, ""


def validate_phone(phone: str) -> tuple[bool, str]:
    """Phone must be 7–15 digits (allows leading +)."""
    phone = phone.strip()
    if not phone:
        return False, "Phone number cannot be empty."
    digits = phone.lstrip("+")
    if not digits.isdigit():
        return False, "Phone number must contain only digits (and optional leading +)."
    if len(digits) < 7 or len(digits) > 15:
        return False, "Phone number must be 7 to 15 digits."
    return True, ""


def validate_email(email: str) -> tuple[bool, str]:
    """Email must match standard pattern."""
    email = email.strip()
    if not email:
        return False, "Email cannot be empty."
    pattern = r"^[\w\.\+\-]+@[\w\-]+\.[a-zA-Z]{2,}$"
    if not re.match(pattern, email):
        return False, "Please enter a valid email address (e.g. user@example.com)."
    return True, ""


def validate_address(address: str) -> tuple[bool, str]:
    if not address.strip():
        return False, "Address cannot be empty."
    return True, ""


def validate_student_fields(name, age, gender, phone, email, address, course) -> tuple[bool, str]:
    """Run all field validators and return first error found."""
    checks = [
        validate_name(name),
        validate_age(age),
        validate_phone(phone),
        validate_email(email),
        validate_address(address),
    ]
    for ok, msg in checks:
        if not ok:
            return False, msg
    if gender == "Select Gender":
        return False, "Please select a gender."
    if course == "Select Course":
        return False, "Please select a course."
    return True, ""


def validate_password(password: str) -> tuple[bool, str]:
    """Password must be at least 6 characters."""
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    return True, ""


# ─────────────────────────────────────────────
#  Photo Helper
# ─────────────────────────────────────────────

def save_photo(src_path: str, student_id: int, assets_dir: str) -> str:
    """
    Copy the photo from src_path to assets_dir with name student_<id>.<ext>.
    Returns the destination path, or empty string on failure.
    """
    try:
        ext = os.path.splitext(src_path)[1].lower()
        dest = os.path.join(assets_dir, f"student_{student_id}{ext}")
        shutil.copy2(src_path, dest)
        return dest
    except Exception:
        return ""


# ─────────────────────────────────────────────
#  Excel Export
# ─────────────────────────────────────────────

def export_to_excel(rows: list, filepath: str) -> tuple[bool, str]:
    """
    Export student rows to an Excel file.
    rows: list of tuples (id, name, age, gender, phone, email, address, course, photo)
    """
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Students"

        headers = ["ID", "Name", "Age", "Gender", "Phone", "Email", "Address", "Course"]
        header_fill   = PatternFill("solid", fgColor="6C63FF")
        header_font   = Font(bold=True, color="FFFFFF", size=11)
        thin_border   = Border(
            left=Side(style="thin"), right=Side(style="thin"),
            top=Side(style="thin"), bottom=Side(style="thin")
        )

        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font      = header_font
            cell.fill      = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border    = thin_border

        ws.row_dimensions[1].height = 22

        for row_idx, row in enumerate(rows, 2):
            # Skip the photo column (last element)
            for col_idx, value in enumerate(row[:8], 1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.alignment = Alignment(vertical="center")
                cell.border    = thin_border
                if row_idx % 2 == 0:
                    cell.fill = PatternFill("solid", fgColor="F0EEFF")

        # Auto-fit columns
        for col in ws.columns:
            max_len = max((len(str(c.value)) if c.value else 0) for c in col)
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 40)

        wb.save(filepath)
        return True, f"Exported {len(rows)} students to:\n{filepath}"
    except ImportError:
        return False, "openpyxl is not installed. Run: pip install openpyxl"
    except Exception as e:
        return False, f"Export failed: {e}"


# ─────────────────────────────────────────────
#  Excel Import
# ─────────────────────────────────────────────

def import_from_excel(filepath: str) -> tuple[bool, list, str]:
    """
    Import students from an Excel file.
    Expected columns (row 1 = header, skipped):
        Name | Age | Gender | Phone | Email | Address | Course
    Only the Name column is strictly required; other fields default to
    empty string so legacy exports don't fail validation.
    Returns (success, list_of_tuples, message).
    """
    try:
        import openpyxl
        wb = openpyxl.load_workbook(filepath)
        ws = wb.active

        students = []
        errors   = []

        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
            if not any(row):          # skip blank rows
                continue

            # Exported files include ID as col 0 — detect and skip it
            if len(row) >= 8 and str(row[0]).isdigit():
                row = row[1:]   # skip ID column

            # Pad to at least 7 columns
            padded = list(row) + [None] * 7
            name, age, gender, phone, email, address, course = [
                str(v).strip() if v is not None and str(v).strip() not in ("", "None") else ""
                for v in padded[:7]
            ]

            # Helper: treat blank, 'None', 'none' as truly empty
            def _empty(v): return not v or v.lower() in ("none", "null", "-", "n/a")

            # Only validate name (required); soft-check others
            ok, msg = validate_name(name)
            if not ok:
                errors.append(f"Row {row_idx}: {msg}")
                continue

            # Age check only if provided and non-empty
            if not _empty(age):
                ok_a, msg_a = validate_age(age)
                if not ok_a:
                    errors.append(f"Row {row_idx} (Age): {msg_a}")
                    continue

            # Phone check only if provided and non-empty
            if not _empty(phone):
                ok_p, msg_p = validate_phone(phone)
                if not ok_p:
                    errors.append(f"Row {row_idx} (Phone): {msg_p}")
                    continue

            # Email check only if provided and non-empty
            if not _empty(email):
                ok_e, msg_e = validate_email(email)
                if not ok_e:
                    errors.append(f"Row {row_idx} (Email): {msg_e}")
                    continue

            students.append((name, age, gender, phone, email, address, course))

        if errors:
            partial = len(students)
            return bool(partial), students, (
                f"Imported {partial} rows with {len(errors)} warning(s):\n" +
                "\n".join(errors)
            )
        return True, students, f"Ready to import {len(students)} students."

    except ImportError:
        return False, [], "openpyxl is not installed. Run: pip install openpyxl"
    except Exception as e:
        return False, [], f"Import failed: {e}"


# ─────────────────────────────────────────────
#  Date helper
# ─────────────────────────────────────────────

def today_str() -> str:
    return datetime.today().strftime("%Y-%m-%d")
