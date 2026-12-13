# Simple Password Manager

A small, encrypted password manager written in Python. It has a desktop window (tkinter) and a command-line version, and both use the same encrypted vault file.

![Demo of the password manager](docs/demo.gif)

▶ [Full demo video with captions (MP4, 66 s)](docs/demo.mp4) · 📖 [How I built it, step by step](docs/HOW_I_BUILT_IT.md)

## Features

- **One master password** unlocks everything. It is never stored anywhere.
- **Strong encryption.** The vault is encrypted with Fernet (AES-128-CBC + HMAC-SHA256). The key is derived from your master password with Scrypt.
- **Password generator** that uses Python's `secrets` module, which is safe for cryptography.
- **Copy to clipboard**, with the clipboard cleared automatically after 20 seconds.
- **Search, add, delete and lock** from the desktop window.
- **Command-line interface** for working from a terminal.
- **Safe saves.** Writes go to a temporary file first, and the vault file can be read only by your user account.

## Screenshots

| | |
|---|---|
| ![Create a master password](docs/screenshots/01-create-master-password.png) | ![Generated password](docs/screenshots/03-first-entry-generated.png) |
| ![Search](docs/screenshots/05-search.png) | ![Copy password](docs/screenshots/06-copied-password.png) |
| ![Delete](docs/screenshots/07-confirm-delete.png) | ![Wrong password](docs/screenshots/09-wrong-password.png) |

All 10 screenshots, one per step, are in [`docs/screenshots`](docs/screenshots).

## Getting started

You need **Python 3.10 or newer**.

### Windows (easiest)

Double-click **`Start Password Manager.bat`**. The first time, it installs the two libraries the program needs, then opens the window.

### Any system

```bash
pip install -r requirements.txt
python password_manager_gui.py
```

On Linux you may need tkinter first: `sudo apt install python3-tk`.

The first time it runs, you choose a master password (at least 10 characters). The encrypted vault is saved as `.simple_vault` in your home folder.

## Command-line usage

```bash
python password_manager.py init                    # create the vault
python password_manager.py add github.com alice    # leave the password blank to generate one
python password_manager.py get github.com          # copies the password to the clipboard
python password_manager.py get github.com --show   # prints the password instead
python password_manager.py list
python password_manager.py delete github.com
python password_manager.py generate 24
```

## How it works

```
master password ──► Scrypt (random 16-byte salt) ──► 32-byte key
                                                        │
your entries (JSON) ──────────────────────────────► Fernet encrypt ──► ~/.simple_vault
                                                                       [salt][ciphertext]
```

1. **Key derivation.** Scrypt (`n=2^15, r=8, p=1`) turns your master password and a random salt into a key. It is deliberately slow, so guessing master passwords by brute force is expensive.
2. **Encryption.** Every entry is stored in one JSON dictionary, and Fernet encrypts it. Fernet includes a tamper check (HMAC).
3. **Wrong-password detection.** A wrong master password produces the wrong key, so the tamper check fails and the vault refuses to open. No password hash needs to be stored.
4. **Lock.** The desktop window drops the decrypted entries and the master password from memory, then goes back to the unlock screen.

| File | Purpose |
|---|---|
| `password_manager.py` | Encryption, the vault file, the password generator and the command-line interface |
| `password_manager_gui.py` | Desktop window. It imports the encryption code from `password_manager.py` |
| `Start Password Manager.bat` | Windows launcher. It finds Python, installs the requirements and opens the window |

## Limitations

This is a learning project. For important passwords, use an audited password manager such as Bitwarden or KeePassXC.

- **A forgotten master password can't be recovered.** Nothing can decrypt the vault without it.
- **No backup or syncing.** The vault is a single file on your computer, so back it up yourself.
- **Python can't reliably erase secrets from memory.** Locking drops references to the data, but copies can stay in memory until Python's garbage collector reuses that space.
- **Clipboard history tools** (such as Windows' Win+V) may keep a copy of a password after the program clears the clipboard.

## License

MIT
