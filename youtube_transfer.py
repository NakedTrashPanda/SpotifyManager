# youtube_transfer.py
"""
YouTube Music Transfer Module
Transfers Spotify content to YouTube Music
"""

import os
import time
import logging
import json
from typing import List, Dict, Optional
from datetime import datetime

from rich.console import Console
from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn, TimeElapsedColumn
from rich.table import Table
from rich import box
from rich.prompt import Prompt, Confirm

from utils import clear_screen, get_account_credentials
from auth import create_spotipy_client
from config import LOG_DIR

# --------------------------------------------------------------------------- #
# SETUP
# --------------------------------------------------------------------------- #
console = Console()
log = logging.getLogger(__name__)

# YouTube Music API will be imported when available
try:
    from ytmusicapi import YTMusic
    from ytmusicapi.setup import setup_oauth
    YTMUSIC_AVAILABLE = True
except ImportError:
    YTMUSIC_AVAILABLE = False
    setup_oauth = None

# --------------------------------------------------------------------------- #
# YOUTUBE MUSIC AUTHENTICATION
# --------------------------------------------------------------------------- #
def setup_youtube_music() -> Optional[YTMusic]:
    """
    Setup YouTube Music authentication
    Returns YTMusic client or None if setup fails
    """
    if not YTMUSIC_AVAILABLE:
        console.print("[red]✗ ytmusicapi not installed[/red]")
        console.print("\n[yellow]Install with:[/yellow]")
        console.print("  pip install ytmusicapi")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return None
    
    console.rule("[bold cyan]YOUTUBE MUSIC SETUP[/bold cyan]")
    console.print("\n[bold white]Authentication Methods:[/bold white]")
    console.print("  [1] Browser Headers (Generate headers_auth.json with ytmusicapi browser)")
    console.print("  [2] OAuth with Google API (Complex - requires setup)")
    console.print("  [3] Use existing oauth.json file")
    console.print("  [4] Use existing headers_auth.json file")
    console.print("  [5] Read headers from 'headers.txt' file (Recommended)")
    console.print("  [6] Paste raw HTTP Headers directly")
    console.print("  [0] Cancel\n")
    
    choice = Prompt.ask("[bold white]Choose method[/bold white]", choices=["0", "1", "2", "3", "4", "5", "6"], default="1")
    
    if choice == "0":
        return None
    
    try:
        if choice == "1":
            # Browser headers method (legacy ytmusicapi browser)
            console.print("\n[bold cyan]═══ LEGACY BROWSER HEADERS METHOD (using ytmusicapi browser) ═══[/bold cyan]")
            console.print("\n[bold red]⚠ This method relies on the `ytmusicapi browser` command to create `headers_auth.json`.[/bold red]")
            console.print("[dim]For direct header input, use option 5 (from headers.txt) or 6 (paste directly).[/dim]\n")
            
            console.print("[bold white]Instructions:[/bold white]\n")
            
            console.print("[bold cyan]Step 1:[/bold cyan] Run this command in Termux or your terminal:")
            console.print("  [bold green]ytmusicapi browser[/bold green]\n")
            
            console.print("[bold cyan]Step 2:[/bold cyan] Follow the prompts. It will ask for:")
            console.print("  • Cookie header")
            console.print("  • X-Goog-AuthUser header\n")
            
            console.print("[bold white]How to get these headers:[/bold white]\n")
            
            console.print("[bold yellow]On Desktop Browser:[/bold yellow]")
            console.print("  1. Open https://music.youtube.com in Chrome/Firefox")
            console.print("  2. Press F12 to open Developer Tools")
            console.print("  3. Go to 'Network' tab")
            console.print("  4. Refresh the page (F5)")
            console.print("  5. Click on any 'browse' request")
            console.print("  6. Scroll to 'Request Headers'")
            console.print("  7. Find and copy:")
            console.print("     • cookie: (long string starting with...)")
            console.print("     • x-goog-authuser: (usually just '0')\n")
            
            console.print("[bold yellow]On Mobile Browser:[/bold yellow]")
            console.print("  1. Install 'HTTP Request Headers' app or similar")
            console.print("  2. Or use desktop browser and copy headers")
            console.print("  3. Paste into Termux when prompted\n")
            
            console.print("[bold yellow]Important:[/bold yellow]")
            console.print("  • Copy the ENTIRE cookie header (it's very long)")
            console.print("  • Don't include 'cookie:' prefix, just the value")
            console.print("  • X-Goog-AuthUser is usually just: 0\n")
            
            if Confirm.ask("[bold white]Have you run 'ytmusicapi browser' and created headers_auth.json?[/bold white]", default=False):
                auth_file = "headers_auth.json"
                
                if not os.path.exists(auth_file):
                    console.print(f"\n[red]✗ {auth_file} not found[/red]")
                    console.print(f"[yellow]Current directory:[/yellow] {os.getcwd()}\n")
                    console.print("[yellow]Troubleshooting:[/yellow]")
                    console.print("  • Make sure you completed the 'ytmusicapi browser' process")
                    console.print("  • Check if the file was created in the directory above")
                    console.print("  • Try running the command again")
                    console.input("\n[dim]Press Enter to continue...[/dim]")
                    return None
                
                try:
                    ytmusic = YTMusic(auth_file)
                    console.print("\n[green]✓ Connected to YouTube Music![/green]")
                    console.print("[dim]Headers are valid and working[/dim]")
                    return ytmusic
                except Exception as e:
                    console.print(f"\n[red]✗ Failed to authenticate: {e}[/red]")
                    console.print("\n[yellow]Possible issues:[/yellow]")
                    console.print("  • Headers may be incomplete or incorrect")
                    console.print("  • Cookie may have expired")
                    console.print("  • Try copying headers again")
                    console.input("\n[dim]Press Enter to continue...[/dim]")
                    return None
            else:
                console.print("\n[bold white]Please run 'ytmusicapi browser' first or consider other options![/bold white]")
                console.input("\n[dim]Press Enter to continue...[/dim]")
                return None
        
        
        elif choice == "2":
            # OAuth with Google API (Complex)
            console.print("\n[bold cyan]═══ OAUTH WITH GOOGLE API ═══[/bold cyan]")
            console.print("\n[bold red]⚠ WARNING: This method requires Google Cloud setup![/bold red]\n")
            
            console.print("[bold white]Setup Requirements:[/bold white]\n")
            
            console.print("[bold cyan]Step 1:[/bold cyan] Create Google Cloud Project")
            console.print("  1. Go to: https://console.cloud.google.com")
            console.print("  2. Create a new project")
            console.print("  3. Enable YouTube Data API v3\n")
            
            console.print("[bold cyan]Step 2:[/bold cyan] Create OAuth Credentials")
            console.print("  1. Go to 'Credentials' page")
            console.print("  2. Create 'OAuth 2.0 Client ID'")
            console.print("  3. Application type: 'Desktop app'")
            console.print("  4. Download JSON file\n")
            
            console.print("[bold cyan]Step 3:[/bold cyan] Get Client ID & Secret")
            console.print("  • From downloaded JSON file")
            console.print("  • Or from the credentials page\n")
            
            console.print("[bold cyan]Step 4:[/bold cyan] Run ytmusicapi oauth")
            console.print("  [bold green]ytmusicapi oauth[/bold green]")
            console.print("  • Enter Client ID when prompted")
            console.print("  • Enter Client Secret when prompted")
            console.print("  • Follow the OAuth flow\n")
            
            console.print("[bold yellow]NOTE:[/bold yellow] The headers methods (option 1, 5, or 6) are MUCH easier!\n")
            
            if Confirm.ask("[bold white]Have you completed Google Cloud setup?[/bold white]", default=False):
                console.print("\n[yellow]After running 'ytmusicapi oauth', come back and select option [3][/yellow]")
            
            console.input("\n[dim]Press Enter to continue...[/dim]")
            return None
        
        elif choice == "3":
            # Use existing oauth.json file
            oauth_file = "oauth.json"
            
            if not os.path.exists(oauth_file):
                console.print(f"[red]✗ {oauth_file} not found[/red]")
                console.print(f"\n[yellow]Current directory:[/yellow] {os.getcwd()}")
                console.print("\n[yellow]To create oauth.json:[/yellow]")
                console.print("  1. Complete Google Cloud setup (see option 2)")
                console.print("  2. Run: [bold green]ytmusicapi oauth[/bold green]")
                console.print("  3. Make sure oauth.json is in this directory")
                console.input("\n[dim]Press Enter to continue...[/dim]")
                return None
            
            try:
                ytmusic = YTMusic(oauth_file)
                console.print("[green]✓ Connected to YouTube Music[/green]")
                return ytmusic
            except Exception as e:
                console.print(f"[red]✗ Failed to authenticate: {e}[/red]")
                console.input("\n[dim]Press Enter to continue...[/dim]")
                return None
        
        elif choice == "4":
            # Use existing headers_auth.json file
            auth_file = None
            
            # Check for different possible filenames
            possible_files = ["headers_auth.json", "browser.json", "headers.json"]
            
            for filename in possible_files:
                if os.path.exists(filename):
                    auth_file = filename
                    console.print(f"[green]✓ Found {filename}[/green]")
                    break
            
            if not auth_file:
                console.print(f"[red]✗ No authentication file found[/red]")
                console.print(f"\n[yellow]Current directory:[/yellow] {os.getcwd()}")
                console.print(f"\n[yellow]Looking for:[/yellow] {', '.join(possible_files)}")
                console.print("\n[yellow]To create headers file:[/yellow]")
                console.print("  1. Run: [bold green]ytmusicapi browser[/bold green]")
                console.print("  2. Follow the prompts to copy headers")
                console.print("  3. File will be created automatically")
                console.input("\n[dim]Press Enter to continue...[/dim]")
                return None
            
            try:
                ytmusic = YTMusic(auth_file)
                console.print("[green]✓ Connected to YouTube Music[/green]")
                return ytmusic
            except Exception as e:
                console.print(f"[red]✗ Failed to authenticate: {e}[/red]")
                
                # Try to provide helpful error messages
                if "oauth" in str(e).lower():
                    console.print("\n[yellow]⚠ The file appears to be in the wrong format[/yellow]")
                    console.print("[yellow]Make sure you ran 'ytmusicapi browser' (not 'ytmusicapi oauth')[/yellow]")
                    console.print("\n[white]Try these steps:[/white]")
                    console.print("  1. Delete the current file")
                    console.print("  2. Run: [bold green]ytmusicapi browser[/bold green]")
                    console.print("  3. Paste the cookie and x-goog-authuser headers")
                    console.print("  4. Try again")
                
                console.input("\n[dim]Press Enter to continue...[/dim]")
                return None
        
        elif choice == "5":
            # Read from headers.txt file
            console.print("\n[bold cyan]═══ READ HEADERS FROM 'headers.txt' FILE ═══[/bold cyan]")
            console.print("\n[bold green]Recommended method for robust header input.[/bold green]\n")
            
            headers_file = "headers.txt"
            if not os.path.exists(headers_file):
                console.print(f"[red]✗ '{headers_file}' not found in current directory.[/red]")
                console.print("\n[bold white]Please create a file named 'headers.txt' in the same directory as this script.[/bold white]")
                console.print("[dim]  Inside 'headers.txt', paste your full HTTP request headers.[/dim]")
                console.print("[dim]  These can be copied directly from your browser's network tab (e.g., from a 'browse' request).[/dim]\n")
                console.print("[bold yellow]Example 'headers.txt' content:[/bold yellow]")
                console.print("[dim]  User-Agent: Mozilla/5.0 (...)[/dim]")
                console.print("[dim]  Accept: */*[/dim]")
                console.print("[dim]  Cookie: SID=...; HSID=...; __Secure-3PAPISID=...[/dim]")
                console.print("[dim]  X-Goog-AuthUser: 0[/dim]")
                console.input("\n[dim]Press Enter to continue...[/dim]")
                return None
            
            try:
                with open(headers_file, 'r', encoding='utf-8') as f:
                    raw_headers_from_file = f.read()
                
                if not raw_headers_from_file.strip():
                    console.print(f"[red]✗ '{headers_file}' is empty.[/red]")
                    console.input("\n[dim]Press Enter to continue...[/dim]")
                    return None
                
                headers_dict = parse_raw_headers(raw_headers_from_file)
                ytmusic_headers = format_for_ytmusicapi(headers_dict)
                
                # Save these headers to headers_auth.json for ytmusicapi client initialization
                auth_file = "headers_auth.json"
                with open(auth_file, 'w', encoding='utf-8') as f:
                    json.dump(ytmusic_headers, f, indent=4)
                
                ytmusic = YTMusic(auth=auth_file)
                console.print("\n[green]✓ Authenticated using headers from 'headers.txt'![/green]")
                console.print(f"[dim]Authentication data saved to '{auth_file}' for future use.[/dim]")
                return ytmusic
            except Exception as e:
                console.print(f"\n[red]✗ Failed to read or authenticate with '{headers_file}': {e}[/red]")
                console.print("[yellow]Please ensure the 'headers.txt' file contains valid HTTP headers.[/yellow]")
                console.input("\n[dim]Press Enter to continue...[/dim]")
                return None
        
        elif choice == "6":
            # Paste raw HTTP Headers directly
            console.print("\n[bold cyan]═══ PASTE RAW HEADERS METHOD ═══[/bold cyan]")
            console.print("\n[bold white]Paste your raw HTTP request headers below.[/bold white]")
            console.print("[dim]These can be copied directly from your browser's network tab (e.g., from a 'browse' request).[/dim]")
            console.print("[dim]Press Enter twice to finish input.[/dim]\n")
            
            raw_headers_input = ""
            while True:
                line = Prompt.ask("", default="EOF")
                if line == "EOF":
                    break
                raw_headers_input += line + "\n"
            
            if not raw_headers_input.strip():
                console.print("[yellow]No headers provided. Returning to menu.[/yellow]")
                console.input("\n[dim]Press Enter to continue...[/dim]")
                return None
            
            try:
                headers_dict = parse_raw_headers(raw_headers_input)
                ytmusic_headers = format_for_ytmusicapi(headers_dict)
                
                auth_file = "headers_auth.json"
                with open(auth_file, 'w', encoding='utf-8') as f:
                    json.dump(ytmusic_headers, f, indent=4)
                
                ytmusic = YTMusic(auth=auth_file)
                console.print("\n[green]✓ Successfully authenticated with provided headers![/green]")
                console.print(f"[dim]Headers saved to '{auth_file}'[/dim]")
                return ytmusic
            except Exception as e:
                console.print(f"\n[red]✗ Failed to parse or authenticate with provided headers: {e}[/red]")
                console.print("[yellow]Please ensure the headers are copied correctly, including all lines.[/yellow]")
                console.input("\n[dim]Press Enter to continue...[/dim]")
                return None

    
    except Exception as e:
        console.print(f"[red]✗ Authentication failed: {e}[/red]")
        log.error(f"YouTube Music authentication failed: {e}")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return None

def parse_raw_headers(raw_headers: str) -> dict:
    """Parse raw HTTP headers into a dictionary."""
    headers_dict = {}
    current_key = None
    current_value = []

    for line in raw_headers.split('\n'):
        line = line.strip() # Use strip() to remove leading/trailing whitespace
        if not line: # Skip empty lines
            continue
        
        # Check if this is a new header (contains : and doesn't start with whitespace)
        if ':' in line and not line.startswith((' ', '\t')):
            # Save previous header if exists
            if current_key:
                headers_dict[current_key] = ' '.join(current_value)
            
            # Parse new header
            key, value = line.split(':', 1)
            current_key = key.strip()
            current_value = [value.strip()]
        elif current_key and line:
            # Continuation of previous header (multiline value)
            current_value.append(line.strip())
    
    # Save last header
    if current_key:
        headers_dict[current_key] = ' '.join(current_value)
    
    return headers_dict

def format_for_ytmusicapi(headers_dict: dict) -> dict:
    """Extract and format headers required by ytmusicapi."""
    ytmusic_headers = {
        "User-Agent": headers_dict.get("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"),
        "Accept": headers_dict.get("Accept", "*/*"),
        "Accept-Language": headers_dict.get("Accept-Language", "en-US,en;q=0.5"),
        "Authorization": headers_dict.get("Authorization", ""),
        "Content-Type": "application/json",
        "X-Goog-AuthUser": headers_dict.get("X-Goog-AuthUser", "0"),
        "x-origin": "https://music.youtube.com",
        "Cookie": headers_dict.get("Cookie", "")
    }
    
    # Remove empty values
    return {k: v for k, v in ytmusic_headers.items() if v}


# --------------------------------------------------------------------------- #
# SEARCH AND MATCH
# --------------------------------------------------------------------------- #
def search_youtube_track(ytmusic: YTMusic, track_name: str, artist_name: str) -> Optional[str]:
    """
    Search for a track on YouTube Music
    Returns video ID if found, None otherwise
    """
    try:
        query = f"{track_name} {artist_name}"
        results = ytmusic.search(query, filter="songs", limit=1)
        
        if results:
            return results[0]["videoId"]
        
        return None
    
    except Exception as e:
        log.error(f"Search failed for '{track_name}' by '{artist_name}': {e}")
        return None



# --------------------------------------------------------------------------- #
# TRANSFER LIKED SONGS
# --------------------------------------------------------------------------- #
def transfer_liked_songs():
    """Transfer Spotify liked songs to YouTube Music"""
    clear_screen()
    console.rule("[bold cyan]TRANSFER LIKED SONGS TO YOUTUBE MUSIC[/bold cyan]")
    
    # Setup YouTube Music
    ytmusic = setup_youtube_music()
    if not ytmusic:
        return
    
    # Setup Spotify
    console.print("\n[bold white]Connecting to Spotify...[/bold white]")
    src_cid, src_csec, src_uri, src_cache = get_account_credentials("SOURCE")
    src_sp = create_spotipy_client(src_cid, src_csec, src_uri, src_cache)
    
    # Fetch liked songs
    console.print("\n[bold white]Fetching liked songs from Spotify...[/bold white]")
    total_tracks = src_sp.current_user_saved_tracks(limit=1)[ "total"]
    
    if total_tracks == 0:
        console.print("[yellow]No liked songs found[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    console.print(f"[green]✓ Found {total_tracks:,} liked songs[/green]")
    
    # Confirm transfer
    if not Confirm.ask(f"\n[bold yellow]Transfer {total_tracks:,} songs to YouTube Music?[/bold yellow]"):
        console.print("[yellow]✗ Cancelled[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    # Fetch all tracks with metadata
    console.print("\n[bold white]Fetching track metadata...[/bold white]")
    tracks = []
    
    offset = 0
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Fetching...", total=total_tracks)
        
        while offset < total_tracks:
            response = src_sp.current_user_saved_tracks(limit=50, offset=offset)
            
            for item in response["items"]:
                track = item["track"]
                if track and not track.get("is_local"):
                    tracks.append({
                        "name": track["name"],
                        "artist": track["artists"][0]["name"] if track["artists"] else "Unknown",
                        "uri": track["uri"]
                    })
                    progress.update(task, advance=1)
            
            offset += 50
    
    console.print(f"[green]✓ Ready to transfer {len(tracks):,} tracks[/green]")
    
    # Create YouTube Music playlist
    playlist_name = Prompt.ask(
        "\n[bold white]YouTube Music playlist name[/bold white]",
        default="Spotify Liked Songs"
    )
    
    try:
        yt_playlist_id = ytmusic.create_playlist(
            playlist_name,
            f"Transferred from Spotify - {datetime.now():%Y-%m-%d}"
        )
        console.print(f"[green]✓ Created playlist '{playlist_name}'[/green]")
    except Exception as e:
        console.print(f"[red]✗ Failed to create playlist: {e}[/red]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    # Transfer tracks
    console.print("\n[bold white]Searching and adding tracks to YouTube Music...[/bold white]")
    console.print("[dim]This may take a while...[/dim]\n")
    
    found = []
    not_found = []
    failed = []
    
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[magenta]Transferring...", total=len(tracks))
        
        for track in tracks:
            try:
                # Search for track
                video_id = search_youtube_track(ytmusic, track["name"], track["artist"])
                
                if video_id:
                    # Add to playlist
                    ytmusic.add_playlist_items(yt_playlist_id, [video_id])
                    found.append(track)
                else:
                    not_found.append(track)
                
                time.sleep(0.3)  # Rate limiting
            
            except Exception as e:
                log.error(f"Failed to add {track['name']}: {e}")
                failed.append(track)
            
            progress.update(task, advance=1)
    
    # Summary
    console.print("\n[bold green]✓ TRANSFER COMPLETE[/bold green]")
    
    summary = Table(box=box.ROUNDED, show_header=False)
    summary.add_column("Status", style="bold white")
    summary.add_column("Count", justify="right", style="cyan")
    
    summary.add_row("✓ Successfully added", f"[green]{len(found):,}[/green]")
    summary.add_row("⚠ Not found on YouTube", f"[yellow]{len(not_found):,}[/yellow]")
    summary.add_row("✗ Failed to add", f"[red]{len(failed):,}[/red]")
    
    console.print(summary)
    
    # Show not found tracks
    if not_found and Confirm.ask("\n[bold white]Show tracks not found on YouTube Music?[/bold white]"):
        console.print(f"\n[yellow]Tracks not found ({len(not_found)}):[/yellow]")
        for i, track in enumerate(not_found[:20], 1):
            console.print(f"  {i}. {track['name']} - {track['artist']}")
        
        if len(not_found) > 20:
            console.print(f"\n[dim]... and {len(not_found) - 20} more[/dim]")
    
    console.input("\n[dim]Press Enter to continue...[/dim]")

# --------------------------------------------------------------------------- #
# TRANSFER PLAYLIST
# --------------------------------------------------------------------------- #
def transfer_playlist():
    """Transfer a specific Spotify playlist to YouTube Music"""
    clear_screen()
    console.rule("[bold cyan]TRANSFER PLAYLIST TO YOUTUBE MUSIC[/bold cyan]")
    
    # Setup YouTube Music
    ytmusic = setup_youtube_music()
    if not ytmusic:
        return
    
    # Setup Spotify
    console.print("\n[bold white]Connecting to Spotify...[/bold white]")
    src_cid, src_csec, src_uri, src_cache = get_account_credentials("SOURCE")
    src_sp = create_spotipy_client(src_cid, src_csec, src_uri, src_cache)
    
    # Get playlists
    from manager import get_all_playlists, display_playlists_table, select_playlist
    
    console.print("\n[bold white]Loading Spotify playlists...[/bold white]")
    playlists = get_all_playlists(src_sp)
    
    if not playlists:
        console.print("[yellow]No playlists found[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    console.print(f"[green]✓ Found {len(playlists)} playlists[/green]\n")
    display_playlists_table(playlists, "SOURCE")
    
    playlist = select_playlist(playlists)
    if not playlist:
        console.print("[yellow]✗ Cancelled[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    # Fetch playlist tracks
    console.print(f"\n[bold white]Fetching tracks from '{playlist['name']}'...[/bold white]")
    
    tracks = []
    offset = 0
    
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Fetching...", total=playlist["tracks"])
        
        while True:
            response = src_sp.playlist_tracks(playlist["id"], limit=100, offset=offset)
            items = response.get("items", [])
            
            if not items:
                break
            
            for item in items:
                track = item.get("track")
                if track and not track.get("is_local"):
                    tracks.append({
                        "name": track["name"],
                        "artist": track["artists"][0]["name"] if track["artists"] else "Unknown",
                        "uri": track["uri"]
                    })
                    progress.update(task, advance=1)
            
            if len(items) < 100:
                break
            
            offset += 100
    
    console.print(f"[green]✓ Found {len(tracks):,} tracks[/green]")
    
    if not tracks:
        console.print("[yellow]No valid tracks to transfer[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    # Confirm
    if not Confirm.ask(f"\n[bold yellow]Transfer '{playlist['name']}' to YouTube Music?[/bold yellow]"):
        console.print("[yellow]✗ Cancelled[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    # Create YouTube Music playlist
    yt_playlist_name = Prompt.ask(
        "\n[bold white]YouTube Music playlist name[/bold white]",
        default=playlist["name"]
    )
    
    try:
        yt_playlist_id = ytmusic.create_playlist(
            yt_playlist_name,
            f"Transferred from Spotify - {datetime.now():%Y-%m-%d}"
        )
        console.print(f"[green]✓ Created playlist '{yt_playlist_name}'[/green]")
    except Exception as e:
        console.print(f"[red]✗ Failed to create playlist: {e}[/red]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    # Transfer tracks (same logic as liked songs)
    console.print("\n[bold white]Searching and adding tracks to YouTube Music...[/bold white]")
    console.print("[dim]This may take a while...[/dim]\n")
    
    found = []
    not_found = []
    failed = []
    
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[magenta]Transferring...", total=len(tracks))
        
        for track in tracks:
            try:
                video_id = search_youtube_track(ytmusic, track["name"], track["artist"])
                
                if video_id:
                    ytmusic.add_playlist_items(yt_playlist_id, [video_id])
                    found.append(track)
                else:
                    not_found.append(track)
                
                time.sleep(0.3)
            
            except Exception as e:
                log.error(f"Failed to add {track['name']}: {e}")
                failed.append(track)
            
            progress.update(task, advance=1)
    
    # Summary
    console.print("\n[bold green]✓ TRANSFER COMPLETE[/bold green]")
    
    summary = Table(box=box.ROUNDED, show_header=False)
    summary.add_column("Status", style="bold white")
    summary.add_column("Count", justify="right", style="cyan")
    
    summary.add_row("✓ Successfully added", f"[green]{len(found):,}[/green]")
    summary.add_row("⚠ Not found on YouTube", f"[yellow]{len(not_found):,}[/yellow]")
    summary.add_row("✗ Failed to add", f"[red]{len(failed):,}[/red]")
    
    console.print(summary)
    
    if not_found and Confirm.ask("\n[bold white]Show tracks not found on YouTube Music?[/bold white]"):
        console.print(f"\n[yellow]Tracks not found ({len(not_found)}):[/yellow]")
        for i, track in enumerate(not_found[:20], 1):
            console.print(f"  {i}. {track['name']} - {track['artist']}")
        
        if len(not_found) > 20:
            console.print(f"\n[dim]... and {len(not_found) - 20} more[/dim]")
    
    console.input("\n[dim]Press Enter to continue...[/dim]")

# --------------------------------------------------------------------------- #
# TRANSFER ALL
# --------------------------------------------------------------------------- #
def transfer_all():
    """Transfer all playlists and liked songs to YouTube Music"""
    clear_screen()
    console.rule("[bold cyan]TRANSFER ALL TO YOUTUBE MUSIC[/bold cyan]")
    
    console.print("\n[bold yellow]⚠ WARNING: This will transfer ALL content[/bold yellow]")
    console.print("  • All liked songs")
    console.print("  • All playlists")
    console.print("\n[dim]This may take a very long time depending on your library size.[/dim]\n")
    
    if not Confirm.ask("[bold red]Are you sure you want to continue?[/bold red]"):
        console.print("[yellow]✗ Cancelled[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    # Setup YouTube Music
    ytmusic = setup_youtube_music()
    if not ytmusic:
        return
    
    # Setup Spotify
    console.print("\n[bold white]Connecting to Spotify...[/bold white]")
    src_cid, src_csec, src_uri, src_cache = get_account_credentials("SOURCE")
    src_sp = create_spotipy_client(src_cid, src_csec, src_uri, src_cache)
    
    # Transfer liked songs first
    console.print("\n[bold cyan]═══ STEP 1: TRANSFERRING LIKED SONGS ═══[/bold cyan]")
    transfer_liked_songs_silent(src_sp, ytmusic)
    
    # Transfer all playlists
    console.print("\n[bold cyan]═══ STEP 2: TRANSFERRING PLAYLISTS ═══[/bold cyan]")
    transfer_all_playlists_silent(src_sp, ytmusic)
    
    console.print("\n[bold green]✓ ALL TRANSFERS COMPLETE![/bold green]")
    console.input("\n[dim]Press Enter to continue...[/dim]")

def transfer_liked_songs_silent(sp, ytmusic):
    """Transfer liked songs without prompts (for batch operation)"""
    console.print("[bold white]Fetching liked songs from Spotify...[/bold white]")
    total_tracks = sp.current_user_saved_tracks(limit=1)[ "total"]
    
    if total_tracks == 0:
        console.print("[yellow]No liked songs found on Spotify SOURCE account to transfer.[/yellow]")
        return
    
    console.print(f"[green]✓ Found {total_tracks:,} liked songs[/green]")
    
    # Fetch all tracks with metadata
    console.print("\n[bold white]Fetching track metadata...[/bold white]")
    tracks = []
    
    offset = 0
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Fetching...", total=total_tracks)
        
        while offset < total_tracks:
            response = sp.current_user_saved_tracks(limit=50, offset=offset)
            
            for item in response["items"]:
                track = item["track"]
                if track and not track.get("is_local"):
                    tracks.append({
                        "name": track["name"],
                        "artist": track["artists"][0]["name"] if track["artists"] else "Unknown",
                        "uri": track["uri"]
                    })
                    progress.update(task, advance=1)
            
            offset += 50
    
    if not tracks:
        console.print("[yellow]No valid tracks to transfer from liked songs.[/yellow]")
        return

    console.print(f"[green]✓ Ready to transfer {len(tracks):,} tracks from liked songs[/green]")

    # Create YouTube Music playlist
    playlist_name = f"Spotify Liked Songs ({datetime.now():%Y-%m-%d %H:%M})"
    try:
        yt_playlist_id = ytmusic.create_playlist(
            playlist_name,
            f"Transferred from Spotify - {datetime.now():%Y-%m-%d}"
        )
        console.print(f"[green]✓ Created YouTube Music playlist '{playlist_name}'[/green]")
    except Exception as e:
        log.error(f"Failed to create YouTube Music playlist for liked songs: {e}")
        console.print(f"[red]✗ Failed to create YouTube Music playlist for liked songs: {e}[/red]")
        return
    
    # Transfer tracks
    console.print("\n[bold white]Searching and adding liked tracks to YouTube Music...[/bold white]")
    
    found = []
    not_found = []
    failed = []
    
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[magenta]Transferring liked songs...", total=len(tracks))
        
        for track in tracks:
            try:
                video_id = search_youtube_track(ytmusic, track["name"], track["artist"])
                
                if video_id:
                    ytmusic.add_playlist_items(yt_playlist_id, [video_id])
                    found.append(track)
                else:
                    not_found.append(track)
                
                time.sleep(0.3)
            
            except Exception as e:
                log.error(f"Failed to add liked song {track['name']} by {track['artist']}: {e}")
                failed.append(track)
            
            progress.update(task, advance=1)
    
    console.print(f"\n[bold green]✓ Liked songs transfer complete. Added {len(found):,} of {len(tracks):,}.[/bold green]")
    if not_found:
        console.print(f"[yellow]⚠ {len(not_found):,} liked songs not found on YouTube Music.[/yellow]")
    if failed:
        console.print(f"[red]✗ {len(failed):,} liked songs failed to add to YouTube Music.[/red]")


def transfer_all_playlists_silent(sp, ytmusic):
    """Transfer all playlists without prompts (for batch operation)"""
    from manager import get_all_playlists # Import here to avoid circular dependency at module level

    console.print("\n[bold white]Loading all Spotify playlists...[/bold white]")
    spotify_playlists = get_all_playlists(sp)

    if not spotify_playlists:
        console.print("[yellow]No Spotify playlists found to transfer.[/yellow]")
        return

    console.print(f"[green]✓ Found {len(spotify_playlists)} Spotify playlists.[/green]")
    console.print("\n[bold white]Starting playlist transfers...[/bold white]")

    for spotify_playlist in spotify_playlists:
        console.print(f"\n[bold cyan]── Transferring playlist: {spotify_playlist['name']} ──[/bold cyan]")
        
        # Fetch tracks for the current Spotify playlist
        tracks = []
        offset = 0
        total_pl_tracks = spotify_playlist["tracks"]

        if total_pl_tracks == 0:
            console.print(f"[yellow]Playlist '{spotify_playlist['name']}' has no tracks. Skipping.[/yellow]")
            continue

        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task(f"[cyan]Fetching tracks for '{spotify_playlist['name']}'...", total=total_pl_tracks)
            
            while True:
                try:
                    response = sp.playlist_tracks(spotify_playlist["id"], limit=100, offset=offset)
                    items = response.get("items", [])
                    
                    if not items:
                        break
                    
                    for item in items:
                        track = item.get("track")
                        if track and not track.get("is_local"):
                            tracks.append({
                                "name": track["name"],
                                "artist": track["artists"][0]["name"] if track["artists"] else "Unknown",
                                "uri": track["uri"]
                            })
                            progress.update(task, advance=1)
                    
                    if len(items) < 100:
                        break
                    
                    offset += 100
                except Exception as e:
                    log.error(f"Error fetching tracks for playlist {spotify_playlist['name']} at offset {offset}: {e}")
                    break
        
        if not tracks:
            console.print(f"[yellow]No valid tracks found for playlist '{spotify_playlist['name']}'. Skipping.[/yellow]")
            continue

        console.print(f"[green]✓ Ready to transfer {len(tracks):,} tracks for '{spotify_playlist['name']}'[/green]")

        # Create YouTube Music playlist
        yt_playlist_name = f"{spotify_playlist['name']} (Transferred {datetime.now():%Y-%m-%d})"
        try:
            yt_playlist_id = ytmusic.create_playlist(
                yt_playlist_name,
                f"Transferred from Spotify playlist '{spotify_playlist['name']}' - {datetime.now():%Y-%m-%d}"
            )
            console.print(f"[green]✓ Created YouTube Music playlist '{yt_playlist_name}'[/green]")
        except Exception as e:
            log.error(f"Failed to create YouTube Music playlist for '{spotify_playlist['name']}': {e}")
            console.print(f"[red]✗ Failed to create YouTube Music playlist for '{spotify_playlist['name']}': {e}[/red]")
            continue # Move to next Spotify playlist
        
        # Transfer tracks
        console.print(f"\n[bold white]Searching and adding tracks for '{spotify_playlist['name']}' to YouTube Music...[/bold white]")
        
        found = []
        not_found = []
        failed = []
        
        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
            TimeRemainingColumn(),
            console=console
        ) as progress:
            task = progress.add_task(f"[magenta]Transferring '{spotify_playlist['name']}'...", total=len(tracks))
            
            for track in tracks:
                try:
                    video_id = search_youtube_track(ytmusic, track["name"], track["artist"])
                    
                    if video_id:
                        ytmusic.add_playlist_items(yt_playlist_id, [video_id])
                        found.append(track)
                    else:
                        not_found.append(track)
                    
                    time.sleep(0.3)
                
                except Exception as e:
                    log.error(f"Failed to add track {track['name']} by {track['artist']} to '{yt_playlist_name}': {e}")
                    failed.append(track)
                
                progress.update(task, advance=1)
        
        console.print(f"\n[bold green]✓ Playlist '{spotify_playlist['name']}' transfer complete. Added {len(found):,} of {len(tracks):,}.[/bold green]")
        if not_found:
            console.print(f"[yellow]⚠ {len(not_found):,} tracks from '{spotify_playlist['name']}' not found on YouTube Music.[/yellow]")
        if failed:
            console.print(f"[red]✗ {len(failed):,} tracks from '{spotify_playlist['name']}' failed to add to YouTube Music.[/red]")


# --------------------------------------------------------------------------- #
# YOUTUBE TRANSFER MENU
# --------------------------------------------------------------------------- #
def youtube_transfer_menu():
    """Main menu for YouTube Music transfers"""
    while True:
        clear_screen()
        console.rule("[bold cyan]YOUTUBE MUSIC TRANSFER[/bold cyan]")
        
        if not YTMUSIC_AVAILABLE:
            console.print("\n[bold red]⚠ ytmusicapi not installed[/bold red]")
            console.print("\n[yellow]Install with:[/yellow]")
            console.print("  pip install ytmusicapi\n")
            console.input("[dim]Press Enter to return to main menu...[/dim]")
            return
        
        console.print("\n[bold white]Transfer Options:[/bold white]\n")
        console.print("  [bold cyan][1][/bold cyan] Transfer Liked Songs")
        console.print("  [bold cyan][2][/bold cyan] Transfer Single Playlist")
        console.print("  [bold cyan][3][/bold cyan] Transfer ALL (Liked Songs + All Playlists)")
        console.print("  [bold cyan][0][/bold cyan] Back to Main Menu\n")
        
        choice = Prompt.ask(
            "[bold white]Choose[/bold white]",
            choices=["0", "1", "2", "3"],
            default="0"
        )
        
        if choice == "0":
            break
        elif choice == "1":
            transfer_liked_songs()
        elif choice == "2":
            transfer_playlist()
        elif choice == "3":
            transfer_all()
