#!/usr/bin/env python3
"""
Desktop window for the simple password manager.
Uses the same encrypted vault as password_manager.py.

Run:  python password_manager_gui.py
Requires: pip install cryptography   (tkinter ships with Python)
"""

import secrets
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import password_manager as pm

CLIPBOARD_MS = 20_000  # clear the clipboard after 20 seconds


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Simple Password Manager")
        self.geometry("460x380")
        self.master_pw = None
        self.salt = None
        self.entries = {}
        self._clip_token = None
        self.show_unlock()

    # ---------- screens ----------

    def clear(self):
        for w in self.winfo_children():
            w.destroy()

    def show_unlock(self):
        self.clear()
        frame = ttk.Frame(self, padding=30)
        frame.pack(expand=True)

        new_vault = not pm.VAULT_PATH.exists()
        title = "Create a master password" if new_vault else "Unlock your vault"
        ttk.Label(frame, text=title, font=("", 14, "bold")).pack(pady=(0, 12))

        pw = ttk.Entry(frame, show="•", width=30)
        pw.pack()
        pw.focus()
        confirm = None
        if new_vault:
            ttk.Label(frame, text="Confirm:").pack(pady=(8, 0))
            confirm = ttk.Entry(frame, show="•", width=30)
            confirm.pack()

        def submit(_=None):
            value = pw.get()
            if new_vault:
                if len(value) < 10:
                    return messagebox.showerror("Too short", "Use at least 10 characters.")
                if value != confirm.get():
                    return messagebox.showerror("Mismatch", "Passwords don't match.")
                pm.save_vault({}, value, secrets.token_bytes(pm.SALT_SIZE))
            try:
                # load_vault calls sys.exit() on a wrong password; catch it here
                self.entries, self.salt = pm.load_vault(value)
            except SystemExit:
                pw.delete(0, tk.END)
                return messagebox.showerror("Locked", "Wrong master password.")
            self.master_pw = value
            self.show_main()

        ttk.Button(frame, text="Create" if new_vault else "Unlock",
                   command=submit).pack(pady=12)
        self.bind("<Return>", submit)

    def show_main(self):
        self.clear()
        self.unbind("<Return>")

        top = ttk.Frame(self, padding=(10, 10, 10, 0))
        top.pack(fill="x")
        ttk.Label(top, text="Search:").pack(side="left")
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self.refresh())
        ttk.Entry(top, textvariable=self.search).pack(side="left", fill="x", expand=True, padx=6)

        self.tree = ttk.Treeview(self, columns=("site", "user"), show="headings", height=10)
        self.tree.heading("site", text="Site")
        self.tree.heading("user", text="Username")
        self.tree.pack(fill="both", expand=True, padx=10, pady=8)
        self.tree.bind("<Double-1>", lambda _: self.copy_password())

        buttons = ttk.Frame(self, padding=(10, 0, 10, 10))
        buttons.pack(fill="x")
        for text, cmd in [("Add", self.add_entry), ("Copy password", self.copy_password),
                          ("Delete", self.delete_entry), ("Lock", self.lock)]:
            ttk.Button(buttons, text=text, command=cmd).pack(side="left", padx=2)

        self.status = ttk.Label(self, text="", foreground="gray")
        self.status.pack(pady=(0, 6))
        self.refresh()

    # ---------- actions ----------

    def refresh(self):
        query = self.search.get().lower()
        self.tree.delete(*self.tree.get_children())
        for site in sorted(self.entries):
            if query in site.lower():
                self.tree.insert("", "end", iid=site, values=(site, self.entries[site]["username"]))

    def selected_site(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Pick one", "Select an entry first.")
            return None
        return sel[0]

    def save(self):
        pm.save_vault(self.entries, self.master_pw, self.salt)

    def add_entry(self):
        site = simpledialog.askstring("Add", "Site:", parent=self)
        if not site:
            return
        user = simpledialog.askstring("Add", "Username:", parent=self) or ""
        pw = simpledialog.askstring("Add", "Password (leave blank to generate):",
                                    parent=self, show="•")
        if not pw:
            pw = pm.generate_password()
        self.entries[site] = {"username": user, "password": pw}
        self.save()
        self.refresh()
        self.copy_to_clipboard(pw, f"Saved {site}. Password copied")

    def copy_password(self):
        site = self.selected_site()
        if site:
            self.copy_to_clipboard(self.entries[site]["password"], f"Copied {site}")

    def copy_to_clipboard(self, text, message):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status.config(text=f"{message} — clears in {CLIPBOARD_MS // 1000}s")
        if self._clip_token:
            self.after_cancel(self._clip_token)
        self._clip_token = self.after(CLIPBOARD_MS, self.clear_clipboard)

    def clear_clipboard(self):
        self.clipboard_clear()
        self.clipboard_append("")
        self._clip_token = None
        if hasattr(self, "status") and self.status.winfo_exists():
            self.status.config(text="Clipboard cleared")

    def delete_entry(self):
        site = self.selected_site()
        if site and messagebox.askyesno("Delete", f"Delete {site}?"):
            del self.entries[site]
            self.save()
            self.refresh()

    def lock(self):
        # forget the decrypted data and the master password
        self.entries, self.master_pw, self.salt = {}, None, None
        self.show_unlock()


if __name__ == "__main__":
    App().mainloop()
