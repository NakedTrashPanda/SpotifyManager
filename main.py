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
from simple_ui import display_menu, get_user_input, confirm_action, show_message, show_success, show_warning, show_error, display_footer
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
            show_warning("Operation cancelled by user.")
        except Exception as e:
            show_error(f"Error: {e}")
        finally:
            get_user_input("Press Enter to return to the menu...")


def show_menu():
    """Main menu loop using the simple UI."""
    while True:
        console.clear()  # Clear screen before printing menu

        # Display the menu
        display_menu(MENU_OPTIONS)

        # Show welcome message
        console.print("Welcome to Spotify Manager!")
        console.print("Select an option from the menu above.\n")

        # Get user choice - default to 0 (Exit)
        choice = get_user_input(
            "Select option",
            choices=list(MENU_OPTIONS.keys()),
            default="0"
        )

        if choice == "0":
            break

        _dispatch_menu_choice(choice)

    show_success("Thanks for using Spotify Manager!")
    display_footer()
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
