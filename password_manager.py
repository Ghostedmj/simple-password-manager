#!/usr/bin/env python3
"""
A simple encrypted password manager.

Usage:
    python password_manager.py init
    python password_manager.py add <site> <username>
    python password_manager.py get <site>          (copies password to clipboard)
    python password_manager.py get <site> --show   (prints it instead)
    python password_manager.py list
    python password_manager.py delete <site>
    python password_manager.py generate [length]

Requires: pip install cryptography pyperclip
"""

import base64
import json
import os
import secrets
import string
import sys
from getpass import getpass
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

VAULT_PATH = Path.home() / ".simple_vault"
SALT_SIZE = 16


# ---------- crypto ----------

def derive_key(master_password: str, salt: bytes) -> bytes:
    """Turn the master password into a 32-byte key. Scrypt is deliberately slow,
    which makes brute-forcing the master password expensive."""
    kdf = Scrypt(salt=salt, length=32, n=2**15, r=8, p=1)
    key = kdf.derive(master_password.encode())
    return base64.urlsafe_b64encode(key)  # Fernet wants base64


def save_vault(entries: dict, master_password: str, salt: bytes) -> None:
    token = Fernet(derive_key(master_password, salt)).encrypt(
        json.dumps(entries).encode()
    )
    tmp = VAULT_PATH.with_suffix(".tmp")
    tmp.write_bytes(salt + token)          # file = [salt][encrypted JSON]
    os.chmod(tmp, 0o600)                   # only you can read it
    tmp.replace(VAULT_PATH)                # atomic write


def load_vault(master_password: str) -> tuple[dict, bytes]:
    if not VAULT_PATH.exists():
        sys.exit("No vault found. Run: python password_manager.py init")
    data = VAULT_PATH.read_bytes()
    salt, token = data[:SALT_SIZE], data[SALT_SIZE:]
    try:
        plaintext = Fernet(derive_key(master_password, salt)).decrypt(token)
    except InvalidToken:
        sys.exit("Wrong master password (or the vault is corrupted).")
    return json.loads(plaintext), salt


# ---------- helpers ----------

def generate_password(length: int = 20) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*-_=+"
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(length))
        # make sure it has at least one of each character class
        if (any(c.islower() for c in pw) and any(c.isupper() for c in pw)
                and any(c.isdigit() for c in pw)
                and any(c in "!@#$%^&*-_=+" for c in pw)):
            return pw


def ask_master() -> str:
    return getpass("Master password: ")


# ---------- commands ----------

def cmd_init():
    if VAULT_PATH.exists():
        sys.exit(f"Vault already exists at {VAULT_PATH}")
    pw = getpass("Choose a master password: ")
    if len(pw) < 10:
        sys.exit("Use at least 10 characters.")
    if pw != getpass("Confirm master password: "):
        sys.exit("Passwords don't match.")
    save_vault({}, pw, secrets.token_bytes(SALT_SIZE))
    print(f"Vault created at {VAULT_PATH}")


def cmd_add(site: str, username: str):
    master = ask_master()
    entries, salt = load_vault(master)
    pw = getpass("Password for site (leave blank to generate one): ")
    if not pw:
        pw = generate_password()
        print(f"Generated: {pw}")
    entries[site] = {"username": username, "password": pw}
    save_vault(entries, master, salt)
    print(f"Saved entry for {site}.")


CLIPBOARD_SECONDS = 20


def copy_to_clipboard(text: str) -> bool:
    """Copy text to the clipboard. Returns False if no clipboard is available."""
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except Exception:
        return False


def cmd_get(site: str, show: bool = False):
    entries, _ = load_vault(ask_master())
    entry = entries.get(site)
    if not entry:
        sys.exit(f"No entry for {site}.")
    print(f"Username: {entry['username']}")
    if show or not copy_to_clipboard(entry["password"]):
        print(f"Password: {entry['password']}")
        return
    print(f"Password copied to clipboard. Clearing in {CLIPBOARD_SECONDS}s "
          "(Ctrl+C to keep it)...")
    import time
    try:
        time.sleep(CLIPBOARD_SECONDS)
        copy_to_clipboard("")
        print("Clipboard cleared.")
    except KeyboardInterrupt:
        print("\nLeft on clipboard.")


def cmd_list():
    entries, _ = load_vault(ask_master())
    if not entries:
        print("(vault is empty)")
    for site in sorted(entries):
        print(f"{site}  ({entries[site]['username']})")


def cmd_delete(site: str):
    master = ask_master()
    entries, salt = load_vault(master)
    if entries.pop(site, None) is None:
        sys.exit(f"No entry for {site}.")
    save_vault(entries, master, salt)
    print(f"Deleted {site}.")


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    cmd, rest = args[0], args[1:]
    if cmd == "init":
        cmd_init()
    elif cmd == "add" and len(rest) == 2:
        cmd_add(*rest)
    elif cmd == "get" and len(rest) == 1:
        cmd_get(rest[0])
    elif cmd == "get" and len(rest) == 2 and rest[1] == "--show":
        cmd_get(rest[0], show=True)
    elif cmd == "list":
        cmd_list()
    elif cmd == "delete" and len(rest) == 1:
        cmd_delete(rest[0])
    elif cmd == "generate":
        print(generate_password(int(rest[0]) if rest else 20))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
