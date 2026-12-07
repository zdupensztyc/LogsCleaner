import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import os
import shutil
import threading
import subprocess
from pathlib import Path
# Author: Ździsław Dupensztyc

BG = "#0f172a"
CARD = "#1e293b"
TEXT = "#e2e8f0"
MUTED = "#94a3b8"
ACCENT = "#2563eb"
ACCENT_HOVER = "#1d4ed8"
DANGER = "#dc2626"
DANGER_HOVER = "#b91c1c"
GHOST_HOVER = "#334155"


def format_size(bytes_count):
    size = float(bytes_count)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}"
        size /= 1024


def is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class CleanerApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("🧹 Cleaner - System Cleanup Tool")
        self.geometry("580x680")
        self.minsize(520, 620)
        self.configure(bg=BG)

        self.is_admin = is_admin()
        self.working = False

        self._setup_style()
        self._build_ui()

    def _setup_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("Title.TLabel",
                        background=BG, foreground="#f8fafc",
                        font=("Segoe UI", 18, "bold"))

        style.configure("Sub.TLabel",
                        background=BG, foreground=MUTED,
                        font=("Segoe UI", 10))

        style.configure("Card.TFrame", background=CARD)

        style.configure("Section.TLabel",
                        background=BG, foreground="#f8fafc",
                        font=("Segoe UI", 12, "bold"))

        style.configure("CardCheck.TCheckbutton",
                        background=CARD, foreground=TEXT,
                        font=("Segoe UI", 11))
        style.map("CardCheck.TCheckbutton",
                  background=[("active", CARD)],
                  foreground=[("active", TEXT)])

        style.configure("Danger.TButton",
                        background=DANGER, foreground="white",
                        font=("Segoe UI", 12, "bold"),
                        padding=(30, 12), borderwidth=0)
        style.map("Danger.TButton",
                  background=[("active", DANGER_HOVER),
                             ("disabled", "#7f1d1d")])

        style.configure("Link.TButton",
                        background=CARD, foreground="#93c5fd",
                        font=("Segoe UI", 10),
                        padding=(10, 4), borderwidth=0)
        style.map("Link.TButton",
                  background=[("active", GHOST_HOVER)],
                  foreground=[("active", "#bfdbfe")])

        style.configure("Ghost.TButton",
                        background=CARD, foreground=TEXT,
                        font=("Segoe UI", 10),
                        padding=(14, 8), borderwidth=0)
        style.map("Ghost.TButton",
                  background=[("active", GHOST_HOVER)])

    def _build_ui(self):
        ttk.Label(self, text="🧹 Cleaner",
                  style="Title.TLabel").pack(pady=(20, 0))
        ttk.Label(self,
                  text="Select what to delete, then click Delete",
                  style="Sub.TLabel").pack(pady=(2, 12))

        card = ttk.Frame(self, style="Card.TFrame")
        card.pack(fill="x", padx=24, pady=(0, 10))

        ttk.Label(card, text="Items to delete:",
                  style="Section.TLabel").pack(anchor="w", padx=18, pady=(14, 6))

        self.categories = [
            ("temp_user", "User temporary files (%TEMP%)",
             Path(os.environ.get("TEMP", "")), False),
            ("temp_windows", "Windows Temp (C:\\Windows\\Temp) - requires administrator",
             Path(os.environ.get("SystemRoot", "C:\\Windows")) / "Temp", True),
            ("prefetch", "Prefetch (C:\\Windows\\Prefetch) - requires administrator",
             Path(os.environ.get("SystemRoot", "C:\\Windows")) / "Prefetch", True),
            ("recent", "Recent documents (Recent)",
             Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Recent", False),
            ("thumbnails", "File thumbnails (thumbcache)",
             Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Explorer", False),
            ("recycle", "Recycle Bin", None, False),
        ]

        self.check_vars = {}
        for key, label, path, needs_admin in self.categories:
            var = tk.BooleanVar(value=False)
            self.check_vars[key] = var
            cb = ttk.Checkbutton(card, text=label, variable=var,
                                 style="CardCheck.TCheckbutton")
            cb.pack(anchor="w", padx=18, pady=3)

        link_row = ttk.Frame(card, style="Card.TFrame")
        link_row.pack(fill="x", padx=12, pady=(8, 12))
        ttk.Button(link_row, text="✓ Select all",
                   style="Link.TButton",
                   command=lambda: self.set_all(True)).pack(side="left")
        ttk.Button(link_row, text="✗ Deselect all",
                   style="Link.TButton",
                   command=lambda: self.set_all(False)).pack(side="left", padx=(6, 0))

        self.delete_btn = ttk.Button(self, text="🗑️  DELETE  🗑️",
                                     style="Danger.TButton",
                                     command=self.start_cleanup)
        self.delete_btn.pack(pady=(4, 8))

        status_frame = ttk.Frame(self)
        status_frame.pack(fill="x", padx=24, pady=(0, 6))

        self.progress = ttk.Progressbar(status_frame, mode="indeterminate", length=180)
        self.progress.pack(side="right")

        self.status_var = tk.StringVar(value="Ready.")
        self.status_label = ttk.Label(status_frame, textvariable=self.status_var,
                                      foreground=MUTED,
                                      font=("Segoe UI", 10))
        self.status_label.pack(side="left")

        self.log = scrolledtext.ScrolledText(
            self, wrap="word", font=("Consolas", 9),
            padx=10, pady=10, relief="flat",
            bg="#0b1220", fg="#cbd5e1", height=9
        )
        self.log.pack(fill="both", expand=True, padx=24, pady=(0, 10))
        self.log.config(state="disabled")

        bottom = ttk.Frame(self)
        bottom.pack(fill="x", padx=24, pady=(0, 14))

        admin_text = ("✔ Administrator" if self.is_admin
                      else "⚠ No admin rights - system sections will be skipped")
        ttk.Label(bottom, text=admin_text,
                  foreground=("#10b981" if self.is_admin else "#f59e0b"),
                  font=("Segoe UI", 9)).pack(side="left")

        ttk.Button(bottom, text="Close",
                   style="Ghost.TButton",
                   command=self.destroy).pack(side="right")

    def set_all(self, value):
        for var in self.check_vars.values():
            var.set(value)

    def log_line(self, text):
        self.log.config(state="normal")
        self.log.insert(tk.END, text + "\n")
        self.log.see(tk.END)
        self.log.config(state="disabled")

    def start_cleanup(self):
        if self.working:
            return

        selected = [c for c in self.categories if self.check_vars[c[0]].get()]
        if not selected:
            messagebox.showwarning("Nothing selected",
                                   "Check at least one category to delete.")
            return

        need_admin = [c[1] for c in selected if c[3] and not self.is_admin]
        if need_admin:
            if not messagebox.askyesno(
                "Administrator required",
                "Selected items require administrator rights:\n\n"
                + "\n".join(f"• {n}" for n in need_admin)
                + "\n\nWithout them they will be skipped. Continue?"
            ):
                return

        if not messagebox.askyesno(
            "Confirm",
            "Are you sure you want to delete the selected items?\n\n"
            + "\n".join(f"• {c[1]}" for c in selected)
        ):
            return

        self.working = True
        self.delete_btn.config(state="disabled")
        self.progress.start(12)
        self.status_var.set("Deleting... please wait.")
        self.log.config(state="normal")
        self.log.delete("1.0", tk.END)
        self.log.config(state="disabled")

        threading.Thread(target=self._worker, args=(selected,), daemon=True).start()

    def _worker(self, selected):
        total_deleted = 0
        total_freed = 0
        total_errors = 0

        for key, label, path, needs_admin in selected:
            if needs_admin and not self.is_admin:
                self.after(0, self.log_line, f"[SKIPPED] {label} (no administrator)")
                continue

            if key == "recycle":
                deleted, freed, errors = self._clean_recycle_bin()
            else:
                deleted, freed, errors = self._clean_dir(path)

            total_deleted += deleted
            total_freed += freed
            total_errors += errors

            if errors > 0:
                self.after(0, self.log_line,
                           f"[PARTIAL] {label}: {deleted} items, "
                           f"{format_size(freed)} - {errors} errors (files in use)")
            else:
                self.after(0, self.log_line,
                           f"[OK] {label}: {deleted} items, {format_size(freed)}")

        self.after(0, self._finish, total_deleted, total_freed, total_errors)

    def _clean_dir(self, path):
        deleted = 0
        freed = 0
        errors = 0

        if not path.exists():
            return 0, 0, 0

        try:
            entries = list(path.iterdir())
        except PermissionError:
            return 0, 0, 0

        for entry in entries:
            try:
                if entry.is_file() or entry.is_symlink():
                    try:
                        freed += entry.stat().st_size
                    except OSError:
                        pass
                    entry.unlink()
                    deleted += 1
                elif entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=False)
                    deleted += 1
            except Exception:
                errors += 1

        return deleted, freed, errors

    def _clean_recycle_bin(self):
        cmd = ["powershell", "-NoProfile", "-Command",
               "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"]
        try:
            kwargs = {}
            if os.name == "nt":
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            subprocess.run(cmd, capture_output=True, timeout=30, **kwargs)
            return 1, 0, 0
        except Exception:
            return 0, 0, 1

    def _finish(self, deleted, freed, errors):
        self.progress.stop()
        self.delete_btn.config(state="normal")
        self.working = False

        summary = (f"Deleted {deleted} items, freed ~{format_size(freed)}"
                   + (f", errors: {errors}" if errors else "")
                   + " ✔")
        self.status_var.set(summary)
        self.log_line("")
        self.log_line("=" * 56)
        self.log_line(summary)
        self.log_line("=" * 56)

        messagebox.showinfo("Finished", summary)
# Author: Ździsław Dupensztyc

if __name__ == "__main__":
    CleanerApp().mainloop()
