# How I built this password manager

This is the step-by-step record of how this project was made: the command-line version first, then the desktop window, then a Windows launcher, a recorded demo, and finally this repository. Each step explains what was added and why, so you can follow along and build it yourself.

> Built with help from Claude, Anthropic's AI assistant.

---

## Step 1 — Decide how it should work

Before writing any code, I settled on a design:

- **One master password** unlocks everything, and it is **never saved**. If it were saved, anyone who found the file could open the vault.
- **All entries live in one encrypted file.** Every site, username and password goes into a single Python dictionary. The dictionary is turned into JSON, encrypted, and written to `~/.simple_vault`.
- **Use well-known encryption, not home-made encryption.** The [`cryptography`](https://cryptography.io) library does all the encryption.

The plan for the vault file:

```
master password ──► Scrypt (random salt) ──► encryption key
entries (JSON)  ──► Fernet encrypt (key) ──► [salt][ciphertext] ──► ~/.simple_vault
```

## Step 2 — Set up the project

```bash
mkdir "Password Manager"
cd "Password Manager"
pip install cryptography
```

Everything is in one file to start with: `password_manager.py`.

## Step 3 — Turn the master password into a key

A password can't be used as an encryption key directly. A **key derivation function** turns it into a 32-byte key. I used **Scrypt** because it is deliberately slow and uses a lot of memory, which makes it expensive for an attacker to try millions of guesses.

```python
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
import base64

def derive_key(master_password: str, salt: bytes) -> bytes:
    kdf = Scrypt(salt=salt, length=32, n=2**15, r=8, p=1)
    key = kdf.derive(master_password.encode())
    return base64.urlsafe_b64encode(key)   # Fernet expects base64
```

The **salt** is 16 random bytes, created once when the vault is made. Because of the salt, two people with the same master password still end up with different keys. The salt doesn't need to be secret, so it is saved at the start of the vault file.

## Step 4 — Encrypt and save the vault

**Fernet** encrypts the data and adds a tamper check (HMAC), so any change to the file is detected.

```python
from cryptography.fernet import Fernet
import json, os

def save_vault(entries, master_password, salt):
    token = Fernet(derive_key(master_password, salt)).encrypt(json.dumps(entries).encode())
    tmp = VAULT_PATH.with_suffix(".tmp")
    tmp.write_bytes(salt + token)   # file layout: [salt][encrypted JSON]
    os.chmod(tmp, 0o600)            # only my user account can read it
    tmp.replace(VAULT_PATH)         # swap the new file in all at once
```

Two safety details:
- The data is **written to a temporary file first**, which then replaces the real file in one step. If the program crashes mid-save, the old vault is still intact.
- `chmod 600` makes the file **readable only by your user account** (on Mac and Linux).

## Step 5 — Load the vault and detect a wrong password

```python
from cryptography.fernet import InvalidToken

def load_vault(master_password):
    data = VAULT_PATH.read_bytes()
    salt, token = data[:16], data[16:]
    try:
        plaintext = Fernet(derive_key(master_password, salt)).decrypt(token)
    except InvalidToken:
        sys.exit("Wrong master password (or the vault is corrupted).")
    return json.loads(plaintext), salt
```

The program never stores a copy of the master password to compare against. A wrong password produces the wrong key, Fernet's tamper check fails, and decryption is refused. That is all it needs to catch a wrong password.

## Step 6 — Generate strong passwords

I used Python's `secrets` module instead of `random`, because `random` is predictable and not safe for passwords. The generator keeps trying until the password has at least one lowercase letter, one uppercase letter, one digit and one symbol.

```python
import secrets, string

def generate_password(length=20):
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*-_=+"
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(length))
        if (any(c.islower() for c in pw) and any(c.isupper() for c in pw)
                and any(c.isdigit() for c in pw) and any(c in "!@#$%^&*-_=+" for c in pw)):
            return pw
```

## Step 7 — Build the command-line interface

Each command is a small function, and `main()` picks one based on the command-line arguments. Passwords are typed with `getpass`, so they don't appear on screen or in the terminal's history.

```bash
python password_manager.py init
python password_manager.py add github.com alice
python password_manager.py get github.com
python password_manager.py list
python password_manager.py delete github.com
python password_manager.py generate 24
```

**Testing:** I saved a vault, loaded it with the right password, then tried a wrong one. The right password returned the entries, the wrong one was rejected, and the generator produced passwords like `syje16usgvxY@K=3zjTs`.

## Step 8 — Copy to the clipboard instead of printing

Printing a password leaves it visible on screen. I added `pyperclip` so `get` copies the password to the clipboard instead, then **clears the clipboard after 20 seconds**:

```bash
pip install pyperclip
```

```python
def copy_to_clipboard(text):
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except Exception:
        return False   # no clipboard available → fall back to printing
```

`get github.com --show` still prints the password when that's needed.

## Step 9 — Build a desktop window with tkinter

`password_manager_gui.py` uses **tkinter**, which comes with Python. The window **doesn't have its own encryption code**. It imports the functions from Step 3 to 6:

```python
import password_manager as pm
entries, salt = pm.load_vault(password)
pm.save_vault(entries, password, salt)
```

Keeping encryption in one place means the window and the command line always read and write the vault the same way.

The window has two screens:

1. **Unlock screen.** It asks you to create a master password (with confirmation) on first launch, or to type it to unlock an existing vault. `load_vault` ends the program on a wrong password because it was written for the command line. The window catches that (`except SystemExit`) and shows an error message instead.
2. **Main screen.**
   - A **search box** that filters the list as you type (`StringVar.trace_add`).
   - A **list of sites and usernames** (`ttk.Treeview`). Passwords are never shown in the list.
   - **Add**: asks for the site, username and password. Leave the password blank and one is generated.
   - **Copy password** (or double-click an entry): copies it to the clipboard. `self.after(20_000, ...)` clears the clipboard after 20 seconds without freezing the window.
   - **Delete**: asks for confirmation first.
   - **Lock**: drops the decrypted entries and the master password from memory and goes back to the unlock screen.

## Step 10 — Add a one-click Windows launcher

So the program can be opened without a terminal, `Start Password Manager.bat`:

1. Looks for Python (`py`, then `python`) and explains how to install it if neither is found.
2. Installs `cryptography` and `pyperclip` the first time only.
3. Opens the window with `pythonw`/`pyw`, so no black console window stays open.

## Step 11 — Test it and record a demo

I ran the real program on a virtual screen (Xvfb) and scripted a full session with `xdotool`, which types and clicks automatically. `ffmpeg` recorded it. The script:

1. Creates a master password.
2. Adds four sites, one with a generated password.
3. Searches for "mail".
4. Double-clicks an entry and checks that the clipboard really contains the password.
5. Deletes an entry.
6. Locks the vault, tries a wrong password (rejected), then unlocks with the right one. All the entries were still there.

The first recording found a bug in the demo script. Clearing the search box with Ctrl+A didn't work in tkinter, so later clicks landed on an empty list. I fixed the script and recorded it again. The captions were then added with `ffmpeg`'s `drawtext` filter, and one screenshot was saved for each step.

- Video: [`docs/demo.mp4`](demo.mp4)
- Screenshots: [`docs/screenshots/`](screenshots)

## Step 12 — Prepare the project for GitHub

- `README.md`: what the project does, how to run it and how it works.
- `requirements.txt`: `cryptography` and `pyperclip`.
- `.gitignore`: keeps the **vault file**, caches and the duplicate demo folder out of the repository. **Never commit your vault.**
- `LICENSE`: MIT.
- `docs/demo.gif`: an animated GIF, because a GitHub README can play a GIF but not an MP4.

---

## What I'd improve next

- **Automatic lock** after a few minutes of inactivity.
- **Edit entries** instead of deleting and re-adding them.
- **Export and import** an encrypted backup.
- A **password strength meter** in the Add dialog.
- **Notes** and **URL** fields for each entry.

## What I learned

- Never build your own encryption. Use a well-tested library and derive keys with a slow function like Scrypt.
- Don't store the master password at all. A wrong key simply fails to decrypt.
- Small details matter for security: hidden typing, clearing the clipboard, safe saves and file permissions.
- Keep the security code in one module and build every interface on top of it.
