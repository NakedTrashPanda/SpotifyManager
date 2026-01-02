# utils.py
import os
import re
import json
import platform
from typing import Dict, Optional
from rich.console import Console
from rich.prompt import Prompt

from config import (
    CREDS_FILE, 
    XOR_KEY, 
    CLIENT_ID_PATTERN, 
    CLIENT_SECRET_PATTERN,
    SOURCE_CACHE,
    DEST_CACHE,
    REDIRECT_URI
)

console = Console()

# --------------------------------------------------------------------------- #
# SYSTEM UTILITIES
# --------------------------------------------------------------------------- #
def clear_screen():
    """Clear terminal screen (cross-platform)"""
    os.system('cls' if os.name == 'nt' else 'clear')



# --------------------------------------------------------------------------- #
# VALIDATION
# --------------------------------------------------------------------------- #
def validate_client_id(s: str) -> bool:
    """Validate Spotify Client ID format"""
    return bool(re.fullmatch(CLIENT_ID_PATTERN, s.lower()))

def validate_client_secret(s: str) -> bool:
    """Validate Spotify Client Secret format"""
    return bool(re.fullmatch(CLIENT_SECRET_PATTERN, s.lower()))

# --------------------------------------------------------------------------- #
# CREDENTIALS MANAGEMENT (XOR Obfuscation)
# --------------------------------------------------------------------------- #
def load_credentials() -> Dict[str, str]:
    """Load credentials from obfuscated file"""
    if not os.path.exists(CREDS_FILE):
        return {}
    
    try:
        with open(CREDS_FILE, "rb") as f:
            encrypted_data = f.read()
        
        # XOR decrypt
        decrypted = "".join(chr(b ^ XOR_KEY) for b in encrypted_data)
        return json.loads(decrypted)
    
    except Exception as e:
        console.print(f"[red]Failed to load credentials: {e}[/red]")
        return {}

def save_credentials(data: Dict[str, str]) -> bool:
    """Save credentials to obfuscated file"""
    try:
        # XOR encrypt
        json_str = json.dumps(data)
        encrypted = bytes(ord(c) ^ XOR_KEY for c in json_str)
        
        with open(CREDS_FILE, "wb") as f:
            f.write(encrypted)
        
        return True
    
    except Exception as e:
        console.print(f"[red]Failed to save credentials: {e}[/red]")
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
        console.print(f"[green]✓ {account} credentials loaded from cache[/green]")
        return client_id, client_secret, REDIRECT_URI, cache_path
    
    # Prompt for new credentials
    console.rule(f"[bold cyan]{account} CREDENTIALS[/bold cyan]")
    
    while True:
        from rich.prompt import Prompt
        
        client_id = Prompt.ask(f"[bold white]  {account} Client ID[/bold white]").strip()
        client_secret = Prompt.ask(f"[bold white]  {account} Client Secret[/bold white]").strip()
        
        if validate_client_id(client_id) and validate_client_secret(client_secret):
            break
        
        console.print("[red]  ✗ Invalid credentials (must be 32 hex characters)[/red]")
    
    # Save credentials
    creds[key_id] = client_id
    creds[key_secret] = client_secret
    
    if save_credentials(creds):
        console.print("[green]  ✓ Credentials saved securely[/green]")
    
    return client_id, client_secret, REDIRECT_URI, cache_path

# --------------------------------------------------------------------------- #
# FILE OPERATIONS
# --------------------------------------------------------------------------- #
def clear_cache_files():
    """Remove all cache files"""
    from config import SOURCE_CACHE, DEST_CACHE, CREDS_FILE
    
    removed = 0
    for filepath in [SOURCE_CACHE, DEST_CACHE, CREDS_FILE]:
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
                removed += 1
            except Exception as e:
                console.print(f"[red]Failed to remove {filepath}: {e}[/red]")
    
    return removed