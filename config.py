# config.py
import os
import json

# === PATHS ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(BASE_DIR, ".cache")
LOG_DIR = os.path.join(BASE_DIR, "logs")
BACKUP_DIR = os.path.join(BASE_DIR, "Backup")

# Create directories
os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)

# === CACHE FILES ===
SOURCE_CACHE = os.path.join(CACHE_DIR, ".cache-source")
DEST_CACHE = os.path.join(CACHE_DIR, ".cache-dest")
CREDS_FILE = os.path.join(CACHE_DIR, "creds.dat")
USER_SETTINGS_FILE = os.path.join(CACHE_DIR, "user_settings.json")

# === USER SETTINGS MANAGEMENT ===
DEFAULT_SETTINGS = {
    "API_BATCH_SIZE": 50,
    "API_RETRY_COUNT": 5,
    "API_BACKOFF_FACTOR": 2,
    "API_TIMEOUT": 10,
    "STEALTH_DELAY": 2.0,
    "NORMAL_DELAY": 1.5,
    "XOR_KEY": 73, # Consider upgrading to Fernet for better security
    "CSV_EXPORT_DIR": BACKUP_DIR # Default CSV export directory
}

def _load_user_settings_from_file():
    """Loads user settings from a JSON file, merging with defaults."""
    if os.path.exists(USER_SETTINGS_FILE):
        try:
            with open(USER_SETTINGS_FILE, 'r') as f:
                loaded_settings = json.load(f)
                # Ensure CSV_EXPORT_DIR uses absolute path if it was relative when saved
                if 'CSV_EXPORT_DIR' in loaded_settings and not os.path.isabs(loaded_settings['CSV_EXPORT_DIR']):
                    loaded_settings['CSV_EXPORT_DIR'] = os.path.join(BASE_DIR, loaded_settings['CSV_EXPORT_DIR'])
                return loaded_settings
        except json.JSONDecodeError:
            # Handle corrupted JSON file by returning empty settings
            return {}
    return {}

def _save_user_settings_to_file(settings):
    """Saves current user settings to a JSON file."""
    os.makedirs(CACHE_DIR, exist_ok=True) # Ensure cache dir exists
    # When saving, store CSV_EXPORT_DIR relative to BASE_DIR if it's within BASE_DIR
    settings_to_save = settings.copy()
    if 'CSV_EXPORT_DIR' in settings_to_save:
        try:
            relative_path = os.path.relpath(settings_to_save['CSV_EXPORT_DIR'], BASE_DIR)
            settings_to_save['CSV_EXPORT_DIR'] = relative_path
        except ValueError: # path is on a different drive
            pass # Keep absolute path
            
    with open(USER_SETTINGS_FILE, 'w') as f:
        json.dump(settings_to_save, f, indent=4)

# Load user settings and merge with defaults
USER_SETTINGS = DEFAULT_SETTINGS.copy()
USER_SETTINGS.update(_load_user_settings_from_file())

# === REDIRECT URIs (Consistent across app) ===
REDIRECT_URI = "http://127.0.0.1:8000/callback"

# === SPOTIFY SCOPES ===
SPOTIFY_SCOPE = (
    "playlist-modify-private "
    "playlist-modify-public "
    "playlist-read-private "
    "user-library-read"
)

# === API SETTINGS (Loaded from USER_SETTINGS) ===
API_BATCH_SIZE = USER_SETTINGS["API_BATCH_SIZE"]
API_RETRY_COUNT = USER_SETTINGS["API_RETRY_COUNT"]
API_BACKOFF_FACTOR = USER_SETTINGS["API_BACKOFF_FACTOR"]
API_TIMEOUT = USER_SETTINGS["API_TIMEOUT"]

# === RATE LIMITING (Loaded from USER_SETTINGS) ===
STEALTH_DELAY = USER_SETTINGS["STEALTH_DELAY"]
NORMAL_DELAY = USER_SETTINGS["NORMAL_DELAY"]

# === XOR ENCRYPTION KEY (Loaded from USER_SETTINGS) ===
XOR_KEY = USER_SETTINGS["XOR_KEY"]

# === CSV EXPORT SETTINGS (Loaded from USER_SETTINGS) ===
CSV_EXPORT_DIR = USER_SETTINGS["CSV_EXPORT_DIR"]

# === VALIDATION PATTERNS ===
CLIENT_ID_PATTERN = r"[a-f0-9]{32}"
CLIENT_SECRET_PATTERN = r"[a-f0-9]{32}"