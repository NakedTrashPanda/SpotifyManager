# Spotify Manager (CLI)

[![Python Version](https://img.shields.io/badge/python-3.7+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A Python-based Command Line Interface (CLI) for managing your Spotify library and transferring music to YouTube Music.

## 2026 API Changes
Spotify has unfortunately completely changed how we access the API, essentially killing the project and projects alike.

### What changes? 
Free accounts have absolutely no access to the official APIs now.

My idea to continue the project for free users is to add the option to use the transfer options based on local CSV files which can be obtained for free through websites like [Skiley](skiley.net) or [TuneMyMusic](tunemymusic.com) for example. 

Premium accounts will of course still be able to use the script. However, they changed and removed some APIs regarding rates and batch requests. I made sure to respect the rate limits and batch requests with the original script, but unfortunately I do not have a premium account to be able to test how the script will work with the changes. 

So until I can get premium or help in some way, and until I can finally get back to my PC, the project will be stagnant. 

## Overview

Spotify Manager is a powerful tool for users who want more control over their Spotify music library. It provides a user-friendly CLI to perform various tasks, from copying liked songs between accounts to detailed playlist management and exporting your data. It also includes a feature to transfer your Spotify library to YouTube Music.

This tool is designed to be run in a terminal and uses the `rich` library for a clean and colorful user experience.

## Features

*   **Copy Liked Songs**: Copy all your liked songs from a source Spotify account to a destination account or a new playlist.
*   **Playlist Manager**:
    *   View all your playlists in a clean, tabular format.
    *   Edit playlist details: rename, change cover image, and toggle public/private status.
    *   Delete playlists.
*   **Compare Playlists**: Compare your liked songs on a source account with a playlist on a destination account to see the differences.
*   **YouTube Music Transfer**:
    *   Transfer your liked songs from Spotify to YouTube Music.
    *   Transfer a specific Spotify playlist to YouTube Music.
    *   Transfer all liked songs and all playlists to YouTube Music.
*   **Export/Backup**:
    *   Export your liked songs or any of your playlists to a `.csv` file.
    *   Select which fields to include in the export (e.g., Track Name, Artist, Album, etc.).
*   **Cache Management**: Easily clear cached Spotify tokens and credentials to re-authenticate.
*   **Configuration Management**: In-app editor for advanced settings like API rate-limiting delays and batch sizes.

## Installation

1.  **Clone the repository (or download the source code):**
    ```bash
    git clone https://github.com/NakedTrashPanda/SpotifyManager.git
    cd SpotifyManager
    ```

2.  **Run the installation script:**
    This script will check for Python 3.7+, install the required dependencies using `pip`, and create the necessary directories.
    ```bash
    bash install.sh
    ```

    If you prefer to install dependencies manually:
    ```bash
    pip install -r requirements.txt
    ```

## Usage

### Running the Application

To start the Spotify Manager, run `main.py` from the project's root directory:

```bash
python3 main.py
```

The application will launch and display the main menu, where you can select from the available options.

### First-Time Setup (Spotify)

The first time you use a feature that requires Spotify access, you will be prompted to enter your Spotify API credentials.

1.  **Get Spotify Credentials**:
    *   Go to the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard).
    *   Log in and create a new application.
    *   You will get a **Client ID** and a **Client Secret**.

2.  **Set the Redirect URI**:
    *   In your Spotify application settings, add a redirect URI.
    *   Use the following exact URI: `http://127.0.0.1:8000/callback`

3.  **Authentication**:
    *   When the CLI prompts you, copy and paste your Client ID and Client Secret.
    *   It will then provide a URL. Open this URL in a browser, authorize the application, and you will be redirected to the URI you set above.
    *   Copy the full URL from your browser's address bar (it may show an error page, which is normal) and paste it back into the CLI.

Your credentials will be saved in an obfuscated file in the `.cache` directory for future sessions.

### Important
It is suggested to use two browsers (one for each account) or at least one session in a private tab to avoid confusion between accounts.

### YouTube Music Authentication

The YouTube Music transfer feature requires authentication with YouTube Music. The application offers several methods, with reading headers from a `headers.txt` file being the recommended approach for simplicity and to avoid terminal pasting issues.

**Recommended Method: Using `headers.txt`**

1.  **Obtain Request Headers**:
    *   Open `https://music.youtube.com` in your web browser.
    *   Open your browser's Developer Tools (usually by pressing `F12`).
    *   Go to the `Network` tab.
    *   Refresh the page (`F5`).
    *   Look for a request named `browse` (it's often the first one or a prominent XHR/Fetch request).
    *   Click on the `browse` request, then find the `Request Headers` section.
    *   Copy all the request headers (User-Agent, Accept, Accept-Language, Cookie, X-Goog-AuthUser, etc.). Ensure you get the entire `Cookie` string, which can be very long.

2.  **Create `headers.txt`**:
    *   In the root directory of this project (`SpotifyManager/`), create a new file named `headers.txt`.
    *   Paste the copied request headers into this `headers.txt` file. Each header should be on its own line, formatted as `Header-Name: Header Value`.

    Example `headers.txt` content:
    ```
    User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (...)*
    Accept: */*
    Accept-Language: en-US,en;q=0.5
    Cookie: SID=...; HSID=...; __Secure-3PAPISID=...; ...*
    X-Goog-AuthUser: 0
    ```
    *Reference & Documents https://ytmusicapi--833.org.readthedocs.build/en/833/setup/browser.html*
    

3.  **Authenticate in the App**:
    *   Run `python3 main.py`.
    *   Navigate to the `YouTube Music Transfer` menu.
    *   Select option `5: Read headers from 'headers.txt' file (Recommended)`.
    *   The application will read your `headers.txt` file, extract the necessary authentication information, and attempt to connect to YouTube Music. If successful, it will create a `headers_auth.json` file for future use.

**Alternative Methods:**

The application also provides other authentication options in the `YouTube Music Transfer` menu:

*   **Option 1: Browser Headers (Generate `headers_auth.json` with `ytmusicapi browser`)**: This is the traditional method using the `ytmusicapi` CLI tool. It will prompt you to manually paste headers into the terminal, which can be cumbersome.
*   **Option 2: OAuth with Google API**: A more complex setup requiring a Google Cloud Project and enabling YouTube Data API v3.
*   **Option 3: Use existing `oauth.json` file**: For users who have already set up OAuth.
*   **Option 4: Use existing `headers_auth.json` file**: For users who have previously authenticated using option 1 or 5.
*   **Option 6: Paste raw HTTP Headers directly**: Similar to option 5, but you paste the headers directly into the terminal prompt during execution. This can still be prone to terminal pasting issues.



## Configuration

You can customize some of the application's behavior through the **Configuration Manager** in the main menu. This allows you to edit settings like:

*   `API_BATCH_SIZE`: The number of items to fetch per API request.
*   `STEALTH_DELAY`: The delay (in seconds) between API calls in "stealth mode" to avoid rate-limiting. Unless you have a very large Playlist (+2000 songs) stealth mode is not needed.
*   `NORMAL_DELAY`: The default delay between API calls.
*   `CSV_EXPORT_DIR`: The directory where playlist backups are saved.

These settings are stored in the `.cache/user_settings.json` file.
### Important 
The default settings are optimized for speed while avoiding rate limits. It is also important for keeping an exact copy of your playlist. Changing these limits can result in unexpected issues or IP bans.

It is only suggested to change batch size for small transfers.



## Contributing

Contributions are welcome! If you'd like to help improve the project, please feel free to fork the repository and submit a pull request.

Some areas for improvement include:

*   Testing and fixing the YouTube Music transfer features.
*   Improving the credential storage from XOR obfuscation to a more secure method like `keyring`.
*   Adding more robust error handling.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
