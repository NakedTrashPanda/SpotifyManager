# utils.py
import os
import re
import json
import platform
from typing import Dict, Optional
import keyring
from cryptography.fernet import Fernet
from rich.prompt import Prompt

# Configure a file-based backend for keyring on headless Linux (like Termux)
# This avoids crashes when no system keyring is available.
if platform.system() == 'Linux' and not os.environ.get('DISPLAY'):
    try:
        from keyrings.alt.file import PlaintextKeyring
        # Set the keyring to a plain text file backend.
        # Note: This is less secure than a system keyring but more compatible.
        keyring.set_keyring(PlaintextKeyring())
    except (ImportError, AttributeError):
        # If keyrings.alt is not installed or has issues, the app will
        # fall back to its default behavior, and the existing error
        # handling within functions will have to manage it.
        pass

from config import (
    CREDS_FILE,
    CLIENT_ID_PATTERN,
    CLIENT_SECRET_PATTERN,
    SOURCE_CACHE,
    DEST_CACHE,
    REDIRECT_URI
)
from ui_context import console
from simple_ui import get_user_input, confirm_action, show_message, show_success, show_warning, show_error

# Service name for keyring
KEYRING_SERVICE_NAME = "SpotifyManager"

# Validation functions


def validate_client_id(s: str) -> bool:
    """Validate Spotify Client ID format"""
    return bool(re.fullmatch(CLIENT_ID_PATTERN, s.lower()))


def validate_client_secret(s: str) -> bool:
    """Validate Spotify Client Secret format"""
    return bool(re.fullmatch(CLIENT_SECRET_PATTERN, s.lower()))

# Credentials management


def _get_encryption_key() -> bytes:
    """
    Get encryption key from keyring or generate a new one.
    """
    key = keyring.get_password(KEYRING_SERVICE_NAME, "encryption_key")
    if key:
        return key.encode('utf-8')

    # Generate new key
    new_key = Fernet.generate_key()
    try:
        keyring.set_password(KEYRING_SERVICE_NAME,
                             "encryption_key", new_key.decode('utf-8'))
        return new_key
    except Exception as e:
        # Fallback for headless environments where keyring might fail
        console.print(
            f"[yellow]Warning: Could not save encryption key to system keyring: {e}[/yellow]")
        console.print(
            "[dim]Using a temporary key for this session only.[/dim]")
        return new_key


def load_credentials() -> Dict[str, str]:
    """Load credentials from encrypted file"""
    if not os.path.exists(CREDS_FILE):
        return {}

    try:
        key = _get_encryption_key()
        fernet = Fernet(key)

        with open(CREDS_FILE, "rb") as f:
            encrypted_data = f.read()

        decrypted_data = fernet.decrypt(encrypted_data)
        return json.loads(decrypted_data.decode('utf-8'))

    except Exception:
        # If decryption fails, assume file is corrupt or from old format
        # and start fresh.
        os.remove(CREDS_FILE)
        return {}


def save_credentials(data: Dict[str, str]) -> bool:
    """Save credentials to encrypted file"""
    try:
        key = _get_encryption_key()
        fernet = Fernet(key)

        json_str = json.dumps(data)
        encrypted_data = fernet.encrypt(json_str.encode('utf-8'))

        with open(CREDS_FILE, "wb") as f:
            f.write(encrypted_data)

        return True

    except Exception as e:
        console.print(f"[red]Error saving credentials: {e}[/red]")
        return False


def get_account_credentials(account: str) -> tuple:
    """
    Get credentials for SOURCE or DEST account
    Returns: (client_id, client_secret, redirect_uri, cache_path)
    """
    key_id = "src_id" if account == "SOURCE" else "dst_id"
    key_secret = "src_sec" if account == "SOURCE" else "dst_sec"
    cache_path = SOURCE_CACHE if account == "SOURCE" else DEST_CACHE

    # Try loading from cache
    creds = load_credentials()
    client_id = creds.get(key_id)
    client_secret = creds.get(key_secret)

    # Validate cached credentials
    if (client_id and client_secret and
        validate_client_id(client_id) and
            validate_client_secret(client_secret)):
        return client_id, client_secret, REDIRECT_URI, cache_path

    # Prompt for new credentials
    show_message(f"Enter {account} CREDENTIALS", title="Credentials")

    while True:
        client_id = get_user_input(f"  {account} Client ID").strip()
        client_secret = get_user_input(f"  {account} Client Secret").strip()

        if validate_client_id(client_id) and validate_client_secret(client_secret):
            break

        show_error("Invalid credentials (must be 32 hex characters)")

    # Save credentials
    creds[key_id] = client_id
    creds[key_secret] = client_secret

    save_credentials(creds)

    return client_id, client_secret, REDIRECT_URI, cache_path

# File operations


def clear_cache_files():
    """Remove all cache files"""
    from config import SOURCE_CACHE, DEST_CACHE, CREDS_FILE

    removed = 0
    for filepath in [SOURCE_CACHE, DEST_CACHE, CREDS_FILE]:
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
                removed += 1
            except Exception:
                pass

    # Also clear the keyring
    try:
        keyring.delete_password(KEYRING_SERVICE_NAME, "encryption_key")
    except Exception:
        pass  # Ignore if it fails (e.g., no backend)

    return removed


def clear_screen():
    """Clear the terminal screen"""
    os.system('cls' if os.name == 'nt' else 'clear')
