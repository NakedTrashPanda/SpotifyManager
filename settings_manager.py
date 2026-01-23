import os
from rich.console import RenderableType
from rich.prompt import Prompt
from rich.table import Table
from rich import box
from rich.text import Text
from rich.console import Group

from utils import get_account_credentials
from config import USER_SETTINGS, DEFAULT_SETTINGS, _save_user_settings_to_file, API_BATCH_SIZE, API_RETRY_COUNT, API_BACKOFF_FACTOR, API_TIMEOUT, STEALTH_DELAY, NORMAL_DELAY
from ui_context import console

# Define configurable settings and their types for validation
CONFIGURABLE_SETTINGS_META = {
    "API_BATCH_SIZE": {"display": "API Batch Size", "type": int, "min": 1, "max": 100},
    "API_RETRY_COUNT": {"display": "API Retry Count", "type": int, "min": 0, "max": 10},
    "API_BACKOFF_FACTOR": {"display": "API Backoff Factor", "type": float, "min": 0.1, "max": 10.0},
    "API_TIMEOUT": {"display": "API Timeout (seconds)", "type": int, "min": 5, "max": 60},
    "STEALTH_DELAY": {"display": "Stealth Mode Delay (seconds)", "type": float, "min": 0.1, "max": 5.0},
    "NORMAL_DELAY": {"display": "Normal Mode Delay (seconds)", "type": float, "min": 0.1, "max": 5.0},
    "CSV_EXPORT_DIR": {"display": "CSV Export Directory", "type": str}
}


def configuration_manager() -> RenderableType:
    """Manages application configuration settings interactively."""
    renderables = []

    while True:
        console.rule("[bold cyan]CONFIGURATION MANAGER[/bold cyan]")

        renderables.append(Text.from_markup(
            "\n[bold white]Current Settings:[/bold white]\n"))
        table = Table(box=box.ROUNDED, show_header=True,
                      header_style="bold magenta")
        table.add_column("#", style="dim", width=4)
        table.add_column("Setting", style="bold white")
        table.add_column("Current Value", style="cyan")
        table.add_column("Default Value", style="dim green")

        settings_keys = list(CONFIGURABLE_SETTINGS_META.keys())
        for i, key in enumerate(settings_keys, 1):
            meta = CONFIGURABLE_SETTINGS_META[key]
            current_value = USER_SETTINGS.get(key, DEFAULT_SETTINGS[key])
            default_value = DEFAULT_SETTINGS[key]
            table.add_row(str(i), meta["display"], str(
                current_value), str(default_value))

        console.print(table)

        console.print("\n[bold white]Actions:[/bold white]")
        console.print(
            "  [1]-to-[{}] Edit a setting".format(len(settings_keys)))
        console.print("  [0] Back to Main Menu\n")

        choice = Prompt.ask(
            "[bold white]Choose[/bold white]",
            choices=["0"] + [str(i) for i in range(1, len(settings_keys) + 1)],
            default="0"
        )

        if choice == "0":
            break

        try:
            setting_index = int(choice) - 1
            selected_key = settings_keys[setting_index]
            meta = CONFIGURABLE_SETTINGS_META[selected_key]
            current_value = USER_SETTINGS.get(
                selected_key, DEFAULT_SETTINGS[selected_key])

            console.print(
                f"\n[bold white]Editing: {meta['display']}[/bold white]")
            console.print(f"  [dim]Current value: {current_value}[/dim]")
            console.print(
                f"  [dim]Default value: {DEFAULT_SETTINGS[selected_key]}[/dim]")

            new_value_str = Prompt.ask(
                f"[bold white]Enter new value for {meta['display']}[/bold white]", default=str(current_value))

            try:
                if selected_key == "CSV_EXPORT_DIR":
                    new_value = str(new_value_str)
                    if not os.path.isdir(new_value):
                        try:
                            os.makedirs(new_value, exist_ok=True)
                        except OSError as e:
                            console.print(
                                f"[red]✗ Could not create directory: {e}[/red]")
                            console.input(
                                "\n[dim]Press Enter to continue...[/dim]")
                            continue

                    if not os.access(new_value, os.W_OK):
                        console.print(
                            f"[red]✗ Directory is not writable: {new_value}[/red]")
                        console.input(
                            "\n[dim]Press Enter to continue...[/dim]")
                        continue

                else:
                    new_value = meta["type"](new_value_str)

                if "min" in meta and new_value < meta["min"]:
                    console.print(
                        f"[red]✗ Value must be at least {meta['min']}[/red]")
                    console.input("\n[dim]Press Enter to continue...[/dim]")
                    continue
                if "max" in meta and new_value > meta["max"]:
                    console.print(
                        f"[red]✗ Value must be at most {meta['max']}[/red]")
                    console.input("\n[dim]Press Enter to continue...[/dim]")
                    continue

                USER_SETTINGS[selected_key] = new_value
                _save_user_settings_to_file(USER_SETTINGS)
                console.print(
                    f"[green]✓ Setting '{meta['display']}' updated to {new_value}[/green]")
            except ValueError:
                console.print(
                    f"[red]✗ Invalid input. Expected a {meta['type'].__name__}.[/red]")
            except Exception as e:
                console.print(
                    f"[red]✗ An unexpected error occurred: {e}[/red]")

            console.input("\n[dim]Press Enter to continue...[/dim]")

        except (ValueError, IndexError):
            console.print("[red]✗ Invalid choice.[/red]")
            console.input("\n[dim]Press Enter to continue...[/dim]")

    return Group(*renderables)
