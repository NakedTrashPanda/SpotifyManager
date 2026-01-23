# ui.py
from rich.console import RenderableType
from rich.layout import Layout
from rich.panel import Panel
from rich.text import Text
from rich import box
from datetime import datetime

from ui_context import console


class AppLayout:
    """A responsive layout for the Spotify Manager application."""

    def __init__(self):
        self.layout = Layout()
        self.layout.split(
            Layout(name="header", size=3),
            Layout(ratio=1, name="main"),
            Layout(size=3, name="footer"),
        )
        self.layout["main"].split_row(
            Layout(name="side"), Layout(name="body", ratio=2))

    def render_header(self):
        """Renders the application header."""
        title = Text("🎵 SPOTIFY MANAGER 🎵",
                     justify="center", style="bold cyan")
        self.layout["header"].update(
            Panel(title, box=box.DOUBLE, border_style="cyan"))

    def render_footer(self):
        """Renders the application footer."""
        footer_text = Text(
            f"Spotify Manager | {datetime.now().year}",
            justify="center",
            style="dim",
        )
        self.layout["footer"].update(
            Panel(footer_text, box=box.ROUNDED, border_style="dim"))

    def render_sidebar(self, content: RenderableType):
        """Renders the sidebar content."""
        self.layout["side"].update(Panel(
            content, title="[bold white]Menu[/bold white]", box=box.ROUNDED, border_style="cyan"))

    def render_body(self, content: RenderableType):
        """Renders the main body content."""
        self.layout["body"].update(Panel(
            content, title="[bold white]Output[/bold white]", box=box.ROUNDED, border_style="green"))

    def get_layout(self) -> Layout:
        """Returns the layout object."""
        return self.layout


def create_menu_panel(menu_data: dict) -> RenderableType:
    """Creates a menu panel from a dictionary of options."""
    menu_text = ""
    for key, (description, dim_text) in menu_data.items():
        menu_text += f"  [bold cyan][{key}][/bold cyan] {description} [dim]({dim_text})[/dim]\n"

    return Text.from_markup(menu_text)


def create_content_panel(content: str, title: str) -> Panel:
    """Creates a styled panel for content."""
    return Panel(content, title=f"[bold white]{title}[/bold white]", box=box.ROUNDED, border_style="green")
