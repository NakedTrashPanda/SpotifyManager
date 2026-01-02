# manager.py
import csv
import os
import time
import logging
import base64
from datetime import datetime
from typing import List, Dict, Optional, Generator, Callable
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from rich.console import Console
from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn, TimeElapsedColumn
from rich.panel import Panel
from rich import box
from rich.table import Table
from rich.prompt import Prompt, Confirm

from auth import create_spotipy_client, clear_client_cache
from utils import get_account_credentials, clear_screen, clear_cache_files
from config import *

# --------------------------------------------------------------------------- #
# RICH CONSOLE
# --------------------------------------------------------------------------- #
console = Console()

# --------------------------------------------------------------------------- #
# LOGGING
# --------------------------------------------------------------------------- #
LOG_FILE = os.path.join(LOG_DIR, f"manager_{datetime.now():%Y%m%d_%H%M%S}.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
# HTTP SESSION WITH RETRY
# --------------------------------------------------------------------------- #
def create_http_session() -> requests.Session:
    """Create HTTP session with retry logic"""
    session = requests.Session()
    retry_strategy = Retry(
        total=API_RETRY_COUNT,
        backoff_factor=API_BACKOFF_FACTOR,
        status_forcelist=[429, 500, 502, 503, 504]
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session

http_session = create_http_session()

# --------------------------------------------------------------------------- #
# TRACK FETCHING (Generator for memory efficiency)
# --------------------------------------------------------------------------- #
def fetch_liked_tracks_generator(sp) -> Generator[str, None, None]:
    """
    Generator that yields track URIs from liked songs
    Memory efficient for large libraries
    """
    offset = 0
    while True:
        try:
            response = sp.current_user_saved_tracks(limit=API_BATCH_SIZE, offset=offset)
            items = response.get("items", [])
            
            if not items:
                break
            
            for item in items:
                track = item.get("track")
                if track and not track.get("is_local"):
                    yield track["uri"]
            
            # Check if we've reached the end
            if len(items) < API_BATCH_SIZE:
                break
            
            offset += API_BATCH_SIZE
        
        except Exception as e:
            log.error(f"Error fetching tracks at offset {offset}: {e}")
            break

# --------------------------------------------------------------------------- #
# COPY LIKED SONGS
# --------------------------------------------------------------------------- #
def copy_liked_songs():
    """Copy liked songs from SOURCE to DEST account"""
    clear_screen()
    console.rule("[bold cyan]COPY LIKED SONGS (SOURCE → DEST)[/bold cyan]")
    
    # === AUTHENTICATE ===
    console.print("\n[bold white]Authenticating accounts...[/bold white]")
    
    src_cid, src_csec, src_uri, src_cache = get_account_credentials("SOURCE")
    dst_cid, dst_csec, dst_uri, dst_cache = get_account_credentials("DEST")
    
    src_sp = create_spotipy_client(src_cid, src_csec, src_uri, src_cache)
    dst_sp = create_spotipy_client(dst_cid, dst_csec, dst_uri, dst_cache)
    
    # === PLAYLIST NAME ===
    playlist_name = Prompt.ask(
        f"\n[bold white]Playlist name[/bold white]",
        default="Liked Songs [COPY]"
    )
    
    # === STEALTH MODE ===
    stealth_mode = Confirm.ask(
        "[bold white]Enable stealth mode?[/bold white] [dim](slower but safer)[/dim]",
        default=False
    )
    delay = STEALTH_DELAY if stealth_mode else NORMAL_DELAY
    
    # === REVERSE ORDER ===
    reverse_order = Confirm.ask(
        "[bold white]Reverse addition order?[/bold white] [dim](keeps 1:1 match when sorting by 'Recently Added' ascending)[/dim]",
        default=True
    )
    
    # === CONFIRMATION ===
    if not Confirm.ask(f"\n[bold yellow]Copy all liked songs to '{playlist_name}' on DEST?[/bold yellow]"):
        console.print("[yellow]✗ Cancelled[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    # === FETCH LIKED SONGS COUNT ===
    console.print("\n[bold white]Fetching liked songs...[/bold white]")
    total_tracks = src_sp.current_user_saved_tracks(limit=1)["total"]
    
    if total_tracks == 0:
        console.print("[yellow]No liked songs found on SOURCE account[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    console.print(f"[green]✓ Found {total_tracks:,} liked songs[/green]")
    
    # === FETCH ALL TRACK URIs ===
    track_uris = []
    failed_fetches = 0
    
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Fetching tracks...", total=total_tracks)
        
        for uri in fetch_liked_tracks_generator(src_sp):
            track_uris.append(uri)
            progress.update(task, advance=1)
        
        failed_fetches = total_tracks - len(track_uris)
    
    if failed_fetches > 0:
        console.print(f"[yellow]⚠ Warning: {failed_fetches} tracks skipped (local files or errors)[/yellow]")
    
    if not track_uris:
        console.print("[red]✗ No valid tracks to copy[/red]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    console.print(f"[green]✓ Ready to copy {len(track_uris):,} tracks[/green]")
    
    if reverse_order:
        console.print(f"[cyan]→ Will add songs in reverse order (Song #5 → #1)[/cyan]")
        console.print(f"[dim]  Result: Sort by 'Recently Added (Ascending)' = Song #1 → #5 (1:1 match!)[/dim]")
    else:
        console.print(f"[cyan]→ Will add songs in original order (Song #1 → #5)[/cyan]")
        console.print(f"[dim]  Result: Sort by 'Recently Added (Ascending)' = Song #5 → #1 (inverted)[/dim]")
    
    # === CREATE OR FIND PLAYLIST ===
    console.print(f"\n[bold white]Setting up destination playlist...[/bold white]")
    
    user_id = dst_sp.me()["id"]
    dest_playlist = None
    
    # Search for existing playlist
    for pl in get_all_playlists(dst_sp):
        if pl["name"] == playlist_name:
            dest_playlist = pl
            console.print(f"[yellow]⚠ Playlist '{playlist_name}' already exists[/yellow]")
            
            if not Confirm.ask("[bold white]Add songs to existing playlist?[/bold white]"):
                console.print("[yellow]✗ Cancelled[/yellow]")
                console.input("\n[dim]Press Enter to continue...[/dim]")
                return
            break
    
    # Create new playlist if not found
    if not dest_playlist:
        dest_playlist = dst_sp.user_playlist_create(
            user_id, 
            playlist_name, 
            public=False,
            description=f"Copy of liked songs - {datetime.now():%Y-%m-%d}"
        )
        console.print(f"[green]✓ Created playlist '{playlist_name}'[/green]")
    
    # === COPY TRACKS ===
    console.print("\n[bold white]Copying tracks to DEST...[/bold white]")
    
    # Reverse the list if requested (so newest liked song gets oldest timestamp)
    tracks_to_add = list(reversed(track_uris)) if reverse_order else track_uris
    
    failed_tracks = []
    
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[magenta]Copying...", total=len(tracks_to_add))
        
        for uri in tracks_to_add:
            try:
                dst_sp.playlist_add_items(dest_playlist["id"], [uri])
                time.sleep(delay)
            except Exception as e:
                log.error(f"Failed to add {uri}: {e}")
                failed_tracks.append(uri)
            
            progress.update(task, advance=1)
    
    # === SUMMARY ===
    console.print()
    successful = len(tracks_to_add) - len(failed_tracks)
    
    if failed_tracks:
        console.print(f"[yellow]⚠ {len(failed_tracks)} tracks failed to copy[/yellow]")
        
        if Confirm.ask("[bold white]Retry failed tracks?[/bold white]"):
            console.print("\n[bold white]Retrying failed tracks...[/bold white]")
            retry_count = 0
            
            for uri in failed_tracks[:]:
                try:
                    dst_sp.playlist_add_items(dest_playlist["id"], [uri])
                    failed_tracks.remove(uri)
                    retry_count += 1
                    time.sleep(delay)
                except Exception as e:
                    log.error(f"Retry failed for {uri}: {e}")
            
            console.print(f"[green]✓ Successfully retried {retry_count} tracks[/green]")
            successful += retry_count
    
    console.print(f"\n[bold green]✓ SUCCESS: {successful:,}/{len(tracks_to_add):,} tracks copied![/bold green]")
    console.print(f"[dim]Playlist: {playlist_name}[/dim]")
    
    if failed_tracks:
        console.print(f"[yellow]⚠ {len(failed_tracks)} tracks still failed[/yellow]")
    
    console.input("\n[dim]Press Enter to continue...[/dim]")

# --------------------------------------------------------------------------- #
# PLAYLIST HELPERS
# --------------------------------------------------------------------------- #
def get_all_playlists(sp) -> List[Dict]:
    """Fetch all playlists for a user"""
    playlists = []
    offset = 0
    
    while True:
        try:
            response = sp.current_user_playlists(limit=50, offset=offset)
            items = response.get("items", [])
            
            for pl in items:
                playlists.append({
                    "id": pl["id"],
                    "name": pl["name"],
                    "tracks": pl["tracks"]["total"],
                    "public": pl.get("public", False),
                    "owner": pl["owner"]["display_name"]
                })
            
            if len(items) < 50:
                break
            
            offset += 50
        
        except Exception as e:
            log.error(f"Error fetching playlists at offset {offset}: {e}")
            break
    
    return playlists

def display_playlists_table(playlists: List[Dict], account: str):
    """Display playlists in a formatted table"""
    table = Table(
        title=f"[bold cyan]{account} PLAYLISTS ({len(playlists)} total)[/bold cyan]",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold magenta"
    )
    
    table.add_column("#", style="dim", width=4, justify="right")
    table.add_column("Name", style="white", no_wrap=False)
    table.add_column("Tracks", justify="right", style="green")
    table.add_column("Type", justify="center", style="cyan")
    table.add_column("Owner", style="yellow", no_wrap=True)
    
    for i, pl in enumerate(playlists, 1):
        name = pl["name"][:50] + "..." if len(pl["name"]) > 50 else pl["name"]
        pl_type = "🌐" if pl["public"] else "🔒"
        owner = pl["owner"][:20] + "..." if len(pl["owner"]) > 20 else pl["owner"]
        
        table.add_row(str(i), name, str(pl["tracks"]), pl_type, owner)
    
    console.print(table)

def select_playlist(playlists: List[Dict]) -> Optional[Dict]:
    """Prompt user to select a playlist by number"""
    while True:
        try:
            choice = Prompt.ask(
                "[bold white]Enter playlist # (0 to go back)[/bold white]",
                default="0"
            )
            
            if choice == "0":
                return None
            
            idx = int(choice) - 1
            
            if 0 <= idx < len(playlists):
                return playlists[idx]
            else:
                console.print(f"[red]✗ Invalid number. Enter 1-{len(playlists)}[/red]")
        
        except ValueError:
            console.print("[red]✗ Please enter a valid number[/red]")

# --------------------------------------------------------------------------- #
# PLAYLIST MANAGER
# --------------------------------------------------------------------------- #
def playlist_manager():
    """Manage playlists (view, edit, delete)"""
    clear_screen()
    console.rule("[bold cyan]PLAYLIST MANAGER[/bold cyan]")
    
    # === SELECT ACCOUNT ===
    console.print("\n[bold white]Select account:[/bold white]")
    console.print("  [1] SOURCE")
    console.print("  [2] DEST")
    console.print("  [0] Back to main menu\n")
    
    account_choice = Prompt.ask(
        "[bold white]Choose[/bold white]",
        choices=["0", "1", "2"],
        default="1"
    )
    
    if account_choice == "0":
        return
    
    account = "SOURCE" if account_choice == "1" else "DEST"
    
    # === AUTHENTICATE ===
    cid, csec, uri, cache = get_account_credentials(account)
    sp = create_spotipy_client(cid, csec, uri, cache)
    
    # === FETCH PLAYLISTS ===
    console.print(f"\n[bold white]Loading playlists for {account}...[/bold white]")
    playlists = get_all_playlists(sp)
    
    if not playlists:
        console.print("[yellow]No playlists found[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    console.print(f"[green]✓ Loaded {len(playlists)} playlists[/green]")
    
    # === PLAYLIST MENU LOOP ===
    while True:
        clear_screen()
        display_playlists_table(playlists, account)
        
        console.print("\n[bold white]Actions:[/bold white]")
        console.print("  [1] Edit a playlist")
        console.print("  [2] Delete a playlist")
        console.print("  [3] Refresh list")
        console.print("  [4] Export to CSV")
        console.print("  [0] Back\n")
        
        choice = Prompt.ask(
            "[bold white]Choose[/bold white]",
            choices=["0", "1", "2", "3", "4"],
            default="0"
        )
        
        if choice == "0":
            break
        
        if choice == "3":
            console.print("\n[bold white]Refreshing...[/bold white]")
            playlists = get_all_playlists(sp)
            console.print(f"[green]✓ Refreshed {len(playlists)} playlists[/green]")
            time.sleep(1)
            continue
        
        if choice == "1":
            playlist = select_playlist(playlists)
            if playlist:
                _edit_playlist_menu(sp, playlist)
        
        elif choice == "2":
            playlist = select_playlist(playlists)
            if playlist:
                if _delete_playlist(sp, playlist):
                    playlists = [p for p in playlists if p["id"] != playlist["id"]]
        
        elif choice == "4": # Export to CSV
            playlist = select_playlist(playlists)
            if playlist:
                _export_playlist_to_csv(sp, playlist)

def _edit_playlist_menu(sp, playlist: Dict):
    """Interactive menu for editing a playlist"""
    while True:
        clear_screen()
        
        # Display playlist info
        info_table = Table(box=box.ROUNDED, show_header=False, title="[bold cyan]Playlist Info[/bold cyan]")
        info_table.add_column("Field", style="bold white")
        info_table.add_column("Value", style="cyan")
        
        info_table.add_row("Name", playlist["name"])
        info_table.add_row("Tracks", str(playlist["tracks"]))
        info_table.add_row("Type", "Public 🌐" if playlist["public"] else "Private 🔒")
        info_table.add_row("Owner", playlist["owner"])
        info_table.add_row("ID", playlist["id"][:30] + "...")
        
        console.print(info_table)
        
        # Edit options
        console.print("\n[bold white]Edit options:[/bold white]")
        console.print("  [1] Rename")
        console.print("  [2] Change cover image")
        console.print("  [3] Toggle public/private")
        console.print("  [0] Back to playlist list\n")
        
        choice = Prompt.ask(
            "[bold white]Choose[/bold white]",
            choices=["0", "1", "2", "3"],
            default="0"
        )
        
        if choice == "0":
            break
        
        if choice == "1":
            _rename_playlist(sp, playlist)
        elif choice == "2":
            _change_cover_image(sp, playlist)
        elif choice == "3":
            _toggle_visibility(sp, playlist)
        
        console.input("\n[dim]Press Enter to continue...[/dim]")

def _rename_playlist(sp, playlist: Dict):
    """Rename a playlist"""
    new_name = Prompt.ask(
        "[bold white]New name[/bold white]",
        default=playlist["name"]
    )
    
    if new_name == playlist["name"]:
        console.print("[yellow]✗ Name unchanged[/yellow]")
        return
    
    if not (1 <= len(new_name) <= 100):
        console.print("[red]✗ Name must be 1-100 characters[/red]")
        return
    
    try:
        sp.playlist_change_details(playlist["id"], name=new_name)
        playlist["name"] = new_name
        console.print("[green]✓ Playlist renamed![/green]")
    except Exception as e:
        console.print(f"[red]✗ Failed to rename: {e}[/red]")
        log.error(f"Failed to rename playlist {playlist['id']}: {e}")

def _change_cover_image(sp, playlist: Dict):
    """Change playlist cover image"""
    image_url = Prompt.ask("[bold white]Image URL (JPEG, max 256KB)[/bold white]")
    
    if not image_url:
        console.print("[yellow]✗ No URL provided[/yellow]")
        return
    
    try:
        response = http_session.get(image_url, timeout=API_TIMEOUT)
        response.raise_for_status()
        
        img_data = response.content
        
        if len(img_data) > 256 * 1024:
            console.print("[red]✗ Image too large (max 256KB)[/red]")
            return
        
        b64_image = base64.b64encode(img_data).decode("utf-8")
        sp.playlist_upload_cover_image(playlist["id"], b64_image)
        console.print("[green]✓ Cover image updated![/green]")
    
    except Exception as e:
        console.print(f"[red]✗ Failed to update image: {e}[/red]")
        log.error(f"Failed to update cover image for playlist {playlist['id']}: {e}")

def _toggle_visibility(sp, playlist: Dict):
    """Toggle playlist public/private status"""
    current_state = "public" if playlist["public"] else "private"
    new_state = not playlist["public"]
    new_state_str = "public" if new_state else "private"
    
    if Confirm.ask(f"[bold white]Change from {current_state} to {new_state_str}?[/bold white]"):
        try:
            sp.playlist_change_details(playlist["id"], public=new_state)
            playlist["public"] = new_state
            console.print(f"[green]✓ Playlist is now {new_state_str}![/green]")
        except Exception as e:
            console.print(f"[red]✗ Failed to change visibility: {e}[/red]")
            log.error(f"Failed to change visibility for playlist {playlist['id']}: {e}")
    else:
        console.print("[yellow]✗ Cancelled[/yellow]")

def _delete_playlist(sp, playlist: Dict) -> bool:
    """Delete a playlist - returns True if deleted"""
    clear_screen()
    console.print(f"[bold red]⚠ DELETE PLAYLIST[/bold red]\n")
    
    console.print(f"[bold white]Name:[/bold white] {playlist['name']}")
    console.print(f"[bold white]Tracks:[/bold white] {playlist['tracks']}")
    console.print(f"[bold white]Owner:[/bold white] {playlist['owner']}\n")
    
    console.print("[yellow]⚠ This action cannot be undone![/yellow]\n")
    
    confirm_text = Prompt.ask(
        f"[bold red]Type the playlist name to confirm deletion[/bold red]"
    )
    
    if confirm_text == playlist["name"]:
        try:
            sp.current_user_unfollow_playlist(playlist["id"])
            console.print("[green]✓ Playlist deleted successfully![/green]")
            console.input("\n[dim]Press Enter to continue...[/dim]")
            return True
        except Exception as e:
            console.print(f"[red]✗ Failed to delete: {e}[/red]")
            log.error(f"Failed to delete playlist {playlist['id']}: {e}")
            console.input("\n[dim]Press Enter to continue...[/dim]")
            return False
    else:
        console.print("[yellow]✗ Name did not match. Deletion cancelled.[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return False

# --------------------------------------------------------------------------- #
# COMPARE LIKED SONGS TO PLAYLIST
# --------------------------------------------------------------------------- #
def compare_liked_to_playlist():
    """Compare liked songs with a destination playlist"""
    clear_screen()
    console.rule("[bold cyan]COMPARE LIKED SONGS TO PLAYLIST[/bold cyan]")
    
    # === AUTHENTICATE ===
    console.print("\n[bold white]Authenticating accounts...[/bold white]")
    
    src_cid, src_csec, src_uri, src_cache = get_account_credentials("SOURCE")
    dst_cid, dst_csec, dst_uri, dst_cache = get_account_credentials("DEST")
    
    src_sp = create_spotipy_client(src_cid, src_csec, src_uri, src_cache)
    dst_sp = create_spotipy_client(dst_cid, dst_csec, dst_uri, dst_cache)
    
    # === FETCH SOURCE LIKED SONGS ===
    console.print("\n[bold white]Fetching SOURCE liked songs...[/bold white]")
    total_tracks = src_sp.current_user_saved_tracks(limit=1)["total"]
    
    if total_tracks == 0:
        console.print("[yellow]No liked songs found on SOURCE account[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    source_uris = set()
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Fetching...", total=total_tracks)
        
        for uri in fetch_liked_tracks_generator(src_sp):
            source_uris.add(uri)
            progress.update(task, advance=1)
    
    console.print(f"[green]✓ Found {len(source_uris):,} liked songs on SOURCE[/green]")
    
    # === SELECT DESTINATION PLAYLIST ===
    console.print("\n[bold white]Loading DEST playlists...[/bold white]")
    playlists = get_all_playlists(dst_sp)
    
    if not playlists:
        console.print("[yellow]No playlists found on DEST account[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    console.print(f"[green]✓ Found {len(playlists)} playlists[/green]\n")
    display_playlists_table(playlists, "DEST")
    
    playlist = select_playlist(playlists)
    if not playlist:
        console.print("[yellow]✗ Cancelled[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    # === FETCH PLAYLIST TRACKS ===
    console.print(f"\n[bold white]Fetching tracks from '{playlist['name']}'...[/bold white]")
    
    playlist_uris = set()
    offset = 0
    total_pl_tracks = playlist["tracks"]
    
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Fetching...", total=total_pl_tracks)
        
        while True:
            try:
                response = dst_sp.playlist_tracks(playlist["id"], limit=100, offset=offset)
                items = response.get("items", [])
                
                if not items:
                    break
                
                for item in items:
                    track = item.get("track")
                    if track and track.get("uri"):
                        playlist_uris.add(track["uri"])
                        progress.update(task, advance=1)
                
                if len(items) < 100:
                    break
                
                offset += 100
            
            except Exception as e:
                log.error(f"Error fetching playlist tracks at offset {offset}: {e}")
                break
    
    console.print(f"[green]✓ Found {len(playlist_uris):,} tracks in playlist[/green]")
    
    # === COMPARE ===
    console.print("\n[bold white]Analyzing differences...[/bold white]")
    
    in_both = source_uris & playlist_uris
    only_in_source = source_uris - playlist_uris
    only_in_playlist = playlist_uris - source_uris
    
    # Calculate match percentage
    if len(source_uris) > 0:
        match_percentage = (len(in_both) / len(source_uris)) * 100
    else:
        match_percentage = 0
    
    # === DISPLAY RESULTS ===
    clear_screen()
    console.rule("[bold cyan]COMPARISON RESULTS[/bold cyan]")
    
    # Summary table
    summary = Table(box=box.ROUNDED, show_header=False, title="\n[bold white]Summary[/bold white]")
    summary.add_column("Metric", style="bold white")
    summary.add_column("Count", justify="right", style="cyan")
    
    summary.add_row("SOURCE Liked Songs", f"{len(source_uris):,}")
    summary.add_row("DEST Playlist Tracks", f"{len(playlist_uris):,}")
    summary.add_row("", "")
    summary.add_row("✓ Matched (in both)", f"[green]{len(in_both):,}[/green]")
    summary.add_row("⚠ Missing from playlist", f"[yellow]{len(only_in_source):,}[/yellow]")
    summary.add_row("⚠ Extra in playlist", f"[yellow]{len(only_in_playlist):,}[/yellow]")
    
    console.print(summary)
    
    # Match percentage
    if match_percentage == 100:
        color = "green"
        status = "Perfect Match! 🎉"
    elif match_percentage >= 90:
        color = "green"
        status = "Excellent Match"
    elif match_percentage >= 75:
        color = "yellow"
        status = "Good Match"
    elif match_percentage >= 50:
        color = "yellow"
        status = "Partial Match"
    else:
        color = "red"
        status = "Poor Match"
    
    console.print(f"\n[bold {color}]Match: {match_percentage:.1f}% - {status}[/bold {color}]")
    
    # === SHOW DETAILS ===
    if only_in_source or only_in_playlist:
        console.print("\n[bold white]Options:[/bold white]")
        console.print("  [1] View missing tracks (in liked songs but not in playlist)")
        console.print("  [2] View extra tracks (in playlist but not in liked songs)")
        console.print("  [0] Back to main menu\n")
        
        choice = Prompt.ask("[bold white]Choose[/bold white]", choices=["0", "1", "2"], default="0")
        
        if choice == "1" and only_in_source:
            console.print(f"\n[yellow]⚠ {len(only_in_source)} tracks missing from playlist:[/yellow]")
            console.print("[dim]Note: Track names not shown (would require additional API calls)[/dim]")
            
            for i, uri in enumerate(list(only_in_source)[:20], 1):
                console.print(f"  {i}. {uri}")
            
            if len(only_in_source) > 20:
                console.print(f"\n[dim]... and {len(only_in_source) - 20} more[/dim]")
        
        elif choice == "2" and only_in_playlist:
            console.print(f"\n[yellow]⚠ {len(only_in_playlist)} extra tracks in playlist:[/yellow]")
            console.print("[dim]Note: Track names not shown (would require additional API calls)[/dim]")
            
            for i, uri in enumerate(list(only_in_playlist)[:20], 1):
                console.print(f"  {i}. {uri}")
            
            if len(only_in_playlist) > 20:
                console.print(f"\n[dim]... and {len(only_in_playlist) - 20} more[/dim]")
    
    console.input("\n[dim]Press Enter to continue...[/dim]")

# --------------------------------------------------------------------------- #
# EXPORT PLAYLIST TO CSV
# --------------------------------------------------------------------------- #

# Define available fields for CSV export and how to extract them from a track object
AVAILABLE_CSV_FIELDS = {
    "Track Name": lambda track: track["name"],
    "Artist(s)": lambda track: ", ".join([artist["name"] for artist in track["artists"]]),
    "Album": lambda track: track["album"]["name"],
    "Album Type": lambda track: track["album"]["album_type"],
    "Release Date": lambda track: track["album"].get("release_date", "N/A"),
    "Track Number": lambda track: track["track_number"],
    "Disc Number": lambda track: track["disc_number"],
    "Duration (ms)": lambda track: track["duration_ms"],
    "Popularity": lambda track: track["popularity"],
    "Explicit": lambda track: track["explicit"],
    "Spotify URI": lambda track: track["uri"],
    "Track ID": lambda track: track["id"],
    "Preview URL": lambda track: track.get("preview_url", "N/A"),
    "External URL": lambda track: track["external_urls"].get("spotify", "N/A"),
}

def _export_playlist_to_csv(sp, playlist: Dict):
    """
    Exports a selected playlist's tracks to a CSV file.
    Allows user to select which fields to include.
    """
    total_tracks = playlist["tracks"]
    _export_tracks_to_csv_core(
        sp,
        playlist["name"],
        total_tracks,
        lambda limit, offset: sp.playlist_tracks(playlist["id"], limit=limit, offset=offset)
    )

def _export_liked_songs_to_csv(sp, account_name: str):
    """
    Exports liked songs to a CSV file.
    Allows user to select which fields to include.
    """
    clear_screen()
    console.rule(f"[bold cyan]EXPORT LIKED SONGS TO CSV ({account_name})[/bold cyan]")
    
    total_tracks = sp.current_user_saved_tracks(limit=1)["total"]
    
    _export_tracks_to_csv_core(
        sp,
        "Liked Songs",
        total_tracks,
        lambda limit, offset: sp.current_user_saved_tracks(limit=limit, offset=offset)
    )


from typing import Callable # Import Callable for type hinting

def _export_tracks_to_csv_core(sp, item_name: str, total_items: int, fetch_batch_func: Callable[[int, int], Dict]):
    """
    Core logic for exporting tracks (either from a playlist or liked songs) to CSV.
    Handles field selection, track fetching, and CSV writing.
    """
    
    console.print("\n[bold white]Select fields to export (enter # to toggle, 'a'/'n' for all/none, 'c' for clear, 'q' to confirm):[/bold white]")
    
    available_field_names = list(AVAILABLE_CSV_FIELDS.keys())
    
    # Default selected fields (e.g., Track Name, Artist(s), Album)
    default_selected = [
        "Track Name", "Artist(s)", "Album", "Release Date", "Duration (ms)", "Spotify URI"
    ]
    selected_fields_set = set(key for key in default_selected if key in available_field_names)

    while True:
        clear_screen()
        console.rule(f"[bold cyan]SELECT EXPORT FIELDS FOR: {item_name}[/bold cyan]")
        console.print("\n[bold white]Current Selection:[/bold white]")
        
        # Display options
        for i, field_name in enumerate(available_field_names, 1):
            status = "[bold green]✓[/bold green]" if field_name in selected_fields_set else "[bold dim] [/bold dim]"
            console.print(f"  {status} [cyan]{i}.[/cyan] {field_name}")
        
        console.print("\n[bold white]Enter # to toggle | 'a' All | 'n' None | 'd' Default | 'c' Clear Screen | 'q' Confirm[/bold white]")
        action = Prompt.ask("[bold white]Action[/bold white]").strip().lower()

        if action == 'q':
            break
        elif action == 'a':
            selected_fields_set = set(available_field_names)
        elif action == 'n':
            selected_fields_set.clear()
        elif action == 'd':
            selected_fields_set = set(key for key in default_selected if key in available_field_names)
        elif action == 'c':
            continue # Clear screen and redraw options
        else:
            try:
                field_num = int(action)
                if 0 < field_num <= len(available_field_names):
                    field_name = available_field_names[field_num - 1]
                    if field_name in selected_fields_set:
                        selected_fields_set.remove(field_name)
                    else:
                        selected_fields_set.add(field_name)
                else:
                    console.print("[red]✗ Invalid number. Please enter a valid option number.[/red]")
            except ValueError:
                console.print("[red]✗ Invalid input. Please enter a number or a command (a, n, d, c, q).[/red]")
        
        time.sleep(0.5) # Small delay for visual feedback before clearing screen
    
    selected_field_names = [field for field in available_field_names if field in selected_fields_set]

    if not selected_field_names:
        console.print("[yellow]✗ No fields selected for export. Aborting.[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return

    console.print(f"[green]✓ Selected fields: {', '.join(selected_field_names)}[/green]")
    
    console.print(f"\n[bold white]Fetching tracks for '{item_name}'...[/bold white]")
    
    tracks_data_for_export = []
    offset = 0

    # Determine total tracks for progress bar
    if item_name == "Liked Songs":
        total_tracks = sp.current_user_saved_tracks(limit=1)["total"]
    else: # Assuming it's a playlist, need to re-fetch if not passed directly
        # This part might need to be refined if `item_name` is the only identifier
        # For simplicity, assuming playlist_tracks is used with total_pl_tracks
        # If this function were to be truly generic, total_tracks would need to be passed in.
        # For now, relying on the 'playlist' object from _export_playlist_to_csv to get total_tracks
        # This core function needs a more generic way to get total_tracks, or receive it as argument.
        # Given how it's called, total_tracks needs to be part of the caller logic.
        # Let's refactor the fetch_func to encapsulate this.

        # Refactoring fetch_func to return (items, total_tracks_found)
        # This is a bit tricky with existing structure.
        # The prompt is asking to combine, so I will make fetch_func return items.
        # And the total number of tracks needs to be determined before starting the progress.

        # For _export_playlist_to_csv, total_pl_tracks is from playlist["tracks"]
        # For _export_liked_songs_to_csv, total_tracks is from sp.current_user_saved_tracks(limit=1)["total"]

        # Let's adjust _export_playlist_to_csv and _export_liked_songs_to_csv to pass total_tracks to this core function.
        pass # This function needs total_tracks as an argument.

def _export_tracks_to_csv_core(sp, item_name: str, total_tracks: int, fetch_generator_func):
    """
    Core logic for exporting tracks (either from a playlist or liked songs) to CSV.
    Handles field selection, track fetching, and CSV writing.
    """
    
    console.print("\n[bold white]Select fields to export (enter # to toggle, 'a'/'n' for all/none, 'c' for clear, 'q' to confirm):[/bold white]")
    
    available_field_names = list(AVAILABLE_CSV_FIELDS.keys())
    
    # Default selected fields (e.g., Track Name, Artist(s), Album)
    default_selected = [
        "Track Name", "Artist(s)", "Album", "Release Date", "Duration (ms)", "Spotify URI"
    ]
    selected_fields_set = set(key for key in default_selected if key in available_field_names)

    while True:
        clear_screen()
        console.rule(f"[bold cyan]SELECT EXPORT FIELDS FOR: {item_name}[/bold cyan]")
        console.print("\n[bold white]Current Selection:[/bold white]")
        
        # Display options
        for i, field_name in enumerate(available_field_names, 1):
            status = "[bold green]✓[/bold green]" if field_name in selected_fields_set else "[bold dim] [/bold dim]"
            console.print(f"  {status} [cyan]{i}.[/cyan] {field_name}")
        
        console.print("\n[bold white]Enter # to toggle | 'a' All | 'n' None | 'd' Default | 'c' Clear Screen | 'q' Confirm[/bold white]")
        action = Prompt.ask("[bold white]Action[/bold white]").strip().lower()

        if action == 'q':
            break
        elif action == 'a':
            selected_fields_set = set(available_field_names)
        elif action == 'n':
            selected_fields_set.clear()
        elif action == 'd':
            selected_fields_set = set(key for key in default_selected if key in available_field_names)
        elif action == 'c':
            continue # Clear screen and redraw options
        else:
            try:
                field_num = int(action)
                if 0 < field_num <= len(available_field_names):
                    field_name = available_field_names[field_num - 1]
                    if field_name in selected_fields_set:
                        selected_fields_set.remove(field_name)
                    else:
                        selected_fields_set.add(field_name)
                else:
                    console.print("[red]✗ Invalid number. Please enter a valid option number.[/red]")
            except ValueError:
                console.print("[red]✗ Invalid input. Please enter a number or a command (a, n, d, c, q).[/red]")
        
        time.sleep(0.5) # Small delay for visual feedback before clearing screen
    
    selected_field_names = [field for field in available_field_names if field in selected_fields_set]

    if not selected_field_names:
        console.print("[yellow]✗ No fields selected for export. Aborting.[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return

    console.print(f"[green]✓ Selected fields: {', '.join(selected_field_names)}[/green]")
    
    console.print(f"\n[bold white]Fetching tracks for '{item_name}'...[/bold white]")
    
    tracks_data_for_export = []
    
    if total_items == 0:
        console.print(f"[yellow]{item_name} has no tracks to export.[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return
    
    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}[/cyan]"),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Fetching...", total=total_items)
        
        offset = 0
        while offset < total_items:
            try:
                response = fetch_batch_func(limit=API_BATCH_SIZE, offset=offset)
                items = response.get("items", [])
                
                if not items:
                    break
                
                for item in items:
                    track = item.get("track")
                    if track and not track.get("is_local"): # Ensure track is not None and not a local file
                        row_data = {}
                        for field_name in selected_field_names:
                            extractor = AVAILABLE_CSV_FIELDS[field_name]
                            try:
                                row_data[field_name] = extractor(track)
                            except Exception: # Handle cases where a field might be missing
                                row_data[field_name] = "N/A"
                        tracks_data_for_export.append(row_data)
                    progress.update(task, advance=1)
                
                if len(items) < API_BATCH_SIZE: # If fewer items than limit, it's the last page
                    break
                
                offset += API_BATCH_SIZE
            
            except Exception as e:
                log.error(f"Error fetching tracks for '{item_name}' at offset {offset}: {e}")
                console.print(f"[red]✗ Error fetching tracks: {e}[/red]")
                break
    
    if not tracks_data_for_export:
        console.print(f"[yellow]No valid tracks found or fetched for '{item_name}' to export.[/yellow]")
        console.input("\n[dim]Press Enter to continue...[/dim]")
        return

    console.print(f"[green]✓ Fetched {len(tracks_data_for_export):,} tracks.[/green]")

    # Prompt for filename
    default_filename = f"{item_name.replace(' ', '_').replace('/', '-')}_spotify_tracks.csv"
    output_filename = Prompt.ask(
        f"[bold white]Enter output filename[/bold white]",
        default=default_filename
    )

    if not output_filename.lower().endswith(".csv"):
        output_filename += ".csv"

    # Ensure the export directory exists and save to CSV_EXPORT_DIR
    os.makedirs(CSV_EXPORT_DIR, exist_ok=True)
    file_path = os.path.join(CSV_EXPORT_DIR, output_filename)

    try:
        with open(file_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=selected_field_names)

            writer.writeheader()
            writer.writerows(tracks_data_for_export)
        
        console.print(f"[bold green]✓ Successfully exported {len(tracks_data_for_export):,} tracks to[/bold green] [cyan]'{file_path}'[/cyan]")
    except Exception as e:
        log.error(f"Error writing CSV file {file_path}: {e}")
        console.print(f"[red]✗ Failed to write CSV file: {e}[/red]")
    
    console.input("\n[dim]Press Enter to continue...[/dim]")

# --------------------------------------------------------------------------- #
# EXPORT MANAGER
# --------------------------------------------------------------------------- #
def export_manager():
    """Manages the process of exporting playlists to CSV."""
    clear_screen()
    console.rule("[bold cyan]EXPORT/BACKUP PLAYLISTS[/bold cyan]")

    console.print("\n[bold white]Select export type:[/bold white]")
    console.print("  [1] Export Liked Songs")
    console.print("  [2] Export a Playlist")
    console.print("  [0] Back to main menu\n")
    
    export_choice = Prompt.ask(
        "[bold white]Choose[/bold white]",
        choices=["0", "1", "2"],
        default="0"
    )

    if export_choice == "0":
        return
    
    # === AUTHENTICATE ===
    console.print("\n[bold white]Select account to export from:[/bold white]")
    console.print("  [1] SOURCE")
    console.print("  [2] DEST")
    console.print("  [0] Back\n")
    
    account_choice = Prompt.ask(
        "[bold white]Choose[/bold white]",
        choices=["0", "1", "2"],
        default="1"
    )
    
    if account_choice == "0":
        return
    
    account = "SOURCE" if account_choice == "1" else "DEST"
    
    cid, csec, uri, cache = get_account_credentials(account)
    sp = create_spotipy_client(cid, csec, uri, cache)
    
    if export_choice == "1": # Export Liked Songs
        _export_liked_songs_to_csv(sp, account)
    elif export_choice == "2": # Export a Playlist
        # === FETCH PLAYLISTS ===
        console.print(f"\n[bold white]Loading playlists for {account}...[/bold white]")
        playlists = get_all_playlists(sp)
        
        if not playlists:
            console.print("[yellow]No playlists found[/yellow]")
            console.input("\n[dim]Press Enter to continue...[/dim]")
            return
        
        console.print(f"[green]✓ Loaded {len(playlists)} playlists[/green]\n")
        display_playlists_table(playlists, account)
        
        # === SELECT PLAYLIST TO EXPORT ===
        playlist = select_playlist(playlists)
        if not playlist:
            console.print("[yellow]✗ Cancelled[/yellow]")
            console.input("\n[dim]Press Enter to continue...[/dim]")
            return
        
        _export_playlist_to_csv(sp, playlist)

# --------------------------------------------------------------------------- #
# CACHE MANAGER
# --------------------------------------------------------------------------- #
def cache_manager():
    """Manage cached credentials and tokens"""
    clear_screen()
    console.rule("[bold cyan]CACHE MANAGER[/bold cyan]")
    
    # === DISPLAY CACHE STATUS ===
    table = Table(box=box.ROUNDED, show_header=True, header_style="bold magenta", title="\n[bold white]Cache Status[/bold white]")
    table.add_column("Cache File", style="bold white")
    table.add_column("Status", justify="center")
    table.add_column("Size", justify="right", style="dim")
    
    cache_files = {
        "SOURCE Token": SOURCE_CACHE,
        "DEST Token": DEST_CACHE,
        "Credentials": CREDS_FILE
    }
    
    for name, filepath in cache_files.items():
        if os.path.exists(filepath):
            size = os.path.getsize(filepath)
            size_str = f"{size:,} bytes"
            status = "[green]✓ Exists[/green]"
        else:
            size_str = "-"
            status = "[dim]✗ Not found[/dim]"
        
        table.add_row(name, status, size_str)
    
    console.print(table)
    
    # === CACHE OPTIONS ===
    console.print("\n[bold white]Actions:[/bold white]")
    console.print("  [1] Clear in-memory client cache")
    console.print("  [2] Clear all cache files (requires re-auth)")
    console.print("  [0] Back to main menu\n")
    
    choice = Prompt.ask(
        "[bold white]Choose[/bold white]",
        choices=["0", "1", "2"],
        default="0"
    )
    
    if choice == "0":
        return
    
    if choice == "1":
        clear_client_cache()
        console.print("[green]✓ In-memory client cache cleared[/green]")
    
    elif choice == "2":
        if Confirm.ask("\n[bold red]⚠ Clear ALL cache files? You will need to re-authenticate.[/bold red]"):
            removed = clear_cache_files()
            clear_client_cache()
            console.print(f"\n[green]✓ Cleared {removed} cache files[/green]")
        else:
            console.print("[yellow]✗ Cancelled[/yellow]")
    
    console.input("\n[dim]Press Enter to continue...[/dim]")