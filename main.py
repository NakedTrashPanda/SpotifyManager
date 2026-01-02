# main.py
import sys
from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel
from rich import box

from manager import copy_liked_songs, playlist_manager, cache_manager, compare_liked_to_playlist, export_manager
from youtube_transfer import youtube_transfer_menu
from utils import clear_screen
from settings_manager import configuration_manager # New import

console = Console()

def show_banner():
    """Display application banner"""
    banner = """
    ╔═══════════════════════════════════════╗
    ║                                       ║
    ║       🎵 SPOTIFY MANAGER 🎵          ║
    ║                                       ║
    ║   Transfer & Manage Your Music       ║
    ║                                       ║
    ╚═══════════════════════════════════════╝
    """
    console.print(Panel(banner, style="bold cyan", box=box.DOUBLE))

def show_menu():
    """Main menu loop"""
    while True:
        clear_screen()
        show_banner()
        
        console.print("\n[bold white]Main Menu:[/bold white]\n")
        console.print("  [bold cyan][1][/bold cyan] Copy Liked Songs       [dim](Spotify → Spotify)[/dim]")
        console.print("  [bold cyan][2][/bold cyan] Compare & Diff         [dim](Compare playlists)[/dim]")
        console.print("  [bold cyan][3][/bold cyan] YouTube Music Transfer [dim](Spotify → YouTube)[/dim]")
        console.print("  [bold cyan][4][/bold cyan] Playlist Manager       [dim](View/Edit/Delete)[/dim]")
        console.print("  [bold cyan][5][/bold cyan] Cache Manager          [dim](Clear tokens & credentials)[/dim]")
        console.print("  [bold cyan][6][/bold cyan] Export/Backup Playlists[dim](Save playlists to CSV)[/dim]")
        console.print("  [bold cyan][7][/bold cyan] Configuration Manager  [dim](Edit app settings)[/dim]")
        console.print("  [bold cyan][0][/bold cyan] Exit\n")
        
        choice = Prompt.ask(
            "[bold white]Select option[/bold white]",
            choices=["0", "1", "2", "3", "4", "5", "6", "7"],
            default="0"
        )
        
        
        def _run_menu_option(func):
            try:
                func()
            except KeyboardInterrupt:
                console.print("\n[yellow]⚠ Operation cancelled by user[/yellow]")
            except Exception as e:
                console.print(f"\n[red]✗ Error: {e}[/red]")
            finally:
                console.input("[dim]Press Enter to continue...[/dim]")

        if choice == "0":
            console.print("\n[bold green]👋 Thanks for using Spotify Manager![/bold green]")
            sys.exit(0)
        
        elif choice == "1":
            _run_menu_option(copy_liked_songs)
        
        elif choice == "2":
            _run_menu_option(compare_liked_to_playlist)
        
        elif choice == "3":
            _run_menu_option(youtube_transfer_menu)
        
        elif choice == "4":
            _run_menu_option(playlist_manager)
        
        elif choice == "5":
            _run_menu_option(cache_manager)
        
        elif choice == "6":
            _run_menu_option(export_manager)

        elif choice == "7":
            _run_menu_option(configuration_manager)

if __name__ == "__main__":
    try:
        show_menu()
    except KeyboardInterrupt:
        console.print("\n\n[yellow]⚠ Interrupted by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[bold red]✗ Fatal error: {e}[/bold red]")
        sys.exit(1)