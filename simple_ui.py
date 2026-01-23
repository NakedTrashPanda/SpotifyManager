"""
Simple UI Module for Spotify Manager

Provides a simple, reliable UI that works well on all terminal types.
"""

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich import box
from datetime import datetime
from typing import Dict, Tuple, List, Optional
import os

from ui_context import console


def display_menu(options: Dict[str, Tuple[str, str]]):
    """
    Displays a simple menu that works reliably on all terminal types.
    """
    # Create a header
    header = Panel(
        Text("🎵 Spotify Manager 🎵", justify="center", style="bold cyan"),
        box=box.ROUNDED,
        border_style="cyan"
    )
    console.print(header)

    # Print menu options
    console.print("\n[bold white]Menu Options:[/bold white]")
    for key, (description, dim_text) in options.items():
        if key == "0":  # Exit option
            console.print(f"  [bold cyan][{key}][/bold cyan] {description} [dim](default)[/dim]")
        else:
            console.print(f"  [bold cyan][{key}][/bold cyan] {description} [dim]({dim_text})[/dim]")

    console.print("")  # Add a blank line


def get_user_input(prompt: str, choices: List[str] = None, default: str = None) -> str:
    """
    Gets input from the user with proper validation.
    """
    if choices:
        if default:
            prompt_with_default = f"{prompt} (default: {default}): "
        else:
            prompt_with_default = f"{prompt}: "
    else:
        prompt_with_default = f"{prompt}: "

    while True:
        user_input = console.input(f"[bold white]{prompt_with_default}[/bold white]").strip()

        # Use default if provided and user presses enter without typing
        if not user_input and default:
            user_input = default

        # Validate if choices are provided
        if choices and user_input not in choices:
            console.print(f"[red]Invalid option. Please select from: {', '.join(choices)}[/red]")
            continue

        return user_input


def confirm_action(message: str, yes_option: str = "y", no_option: str = "n") -> bool:
    """
    Gets confirmation from the user.
    """
    while True:
        response = console.input(
            f"[bold yellow]{message} (Y/n):[/bold yellow] "
        ).lower().strip()

        # Default to yes if user just presses enter
        if response == "":
            return True
        elif response in [yes_option, yes_option[0]]:  # Accept full word or first letter
            return True
        elif response in [no_option, no_option[0]]:  # Accept full word or first letter
            return False
        else:
            console.print(f"[red]Please enter '{yes_option}' or '{no_option}'[/red]")


def show_message(message: str, style: str = "white", title: str = "Message"):
    """
    Shows a message in a styled panel.
    """
    panel = Panel(
        Text(message, style=style), 
        title=f"[bold white]{title}[/bold white]",
        box=box.ROUNDED, 
        border_style=style if style != "white" else "blue"
    )
    console.print(panel)


def show_success(message: str):
    """Shows a success message."""
    show_message(message, style="green", title="Success")


def show_warning(message: str):
    """Shows a warning message."""
    show_message(message, style="yellow", title="Warning")


def show_error(message: str):
    """Shows an error message."""
    show_message(message, style="red", title="Error")


def clear_screen():
    """Clears the screen."""
    os.system('cls' if os.name == 'nt' else 'clear')


def display_footer():
    """
    Displays a simple footer.
    """
    footer = Text(f"Spotify Manager | © {datetime.now().year}", justify="center", style="dim")
    console.print(Panel(footer, box=box.ROUNDED, border_style="dim"))