"""
Main module for the Spotify Manager application.

This module contains the primary entry point and menu system for the Spotify Manager CLI application.
It orchestrates the various functionalities by importing and calling functions from other modules.
"""

import sys
from rich.prompt import Prompt
from rich.text import Text

from manager import copy_liked_songs, playlist_manager, cache_manager, compare_liked_to_playlist, export_manager
from youtube_transfer import youtube_transfer_menu
from settings_manager import configuration_manager
from ui import AppLayout, create_menu_panel, create_content_panel
from ui_context import console

MENU_OPTIONS = {
    "1": ("Copy Liked Songs", "Spotify → Spotify"),
    "2": ("Compare & Diff", "Compare playlists"),
    "3": ("YouTube Music Transfer", "Spotify → YouTube"),
    "4": ("Playlist Manager", "View/Edit/Delete"),
    "5": ("Cache Manager", "Clear tokens & credentials"),
    "6": ("Export/Backup Playlists", "Save playlists to CSV"),
    "7": ("Configuration Manager", "Edit app settings"),
    "0": ("Exit", "Close the application"),
}


def _dispatch_menu_choice(choice: str):
    """Helper to dispatch the chosen menu option."""
    menu_funcs = {
        "1": copy_liked_songs,
        "2": compare_liked_to_playlist,
        "3": youtube_transfer_menu,
        "4": playlist_manager,
        "5": cache_manager,
        "6": export_manager,
        "7": configuration_manager,
    }

    if choice in menu_funcs:
        try:
            menu_funcs[choice]()
        except KeyboardInterrupt:
            console.print("[yellow]⚠ Operation cancelled by user.[/yellow]")
        except Exception as e:
            console.print(f"[red]✗ Error: {e}[/red]")
        finally:
            console.input(
                "\n[dim]Press Enter to return to the menu...[/dim]")


def show_menu():
    """Main menu loop using the new layout."""
    layout_manager = AppLayout()
    layout = layout_manager.get_layout()

    while True:
        layout_manager.render_header()
        layout_manager.render_footer()
        layout_manager.render_sidebar(create_menu_panel(MENU_OPTIONS))
        layout_manager.render_body(Text(
            "Welcome to Spotify Manager!\nSelect an option from the menu.", justify="center"))

        console.print(layout)

        choice = Prompt.ask(
            "\n[bold white]Select option[/bold white]",
            choices=MENU_OPTIONS.keys(),
            default="0"
        )

        if choice == "0":
            break

        _dispatch_menu_choice(choice)

    console.print(
        "\n[bold green]👋 Thanks for using Spotify Manager![/bold green]")
    sys.exit(0)


if __name__ == "__main__":
    try:
        show_menu()
    except KeyboardInterrupt:
        console.print("\n\n[yellow]⚠ Interrupted by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[bold red]✗ Fatal error: {e}[/bold red]")
        sys.exit(1)
