# auth.py
from spotipy.oauth2 import SpotifyOAuth
from spotipy import Spotify
from rich.console import Console
from typing import Optional

from config import SPOTIFY_SCOPE

console = Console()

# Cache for Spotify clients to avoid re-authentication
_client_cache = {}

def create_spotipy_client(
    client_id: str, 
    client_secret: str, 
    redirect_uri: str, 
    cache_path: str,
    force_refresh: bool = False
) -> Spotify:
    """
    Create or retrieve cached Spotify client
    
    Args:
        client_id: Spotify app client ID
        client_secret: Spotify app client secret
        redirect_uri: OAuth redirect URI
        cache_path: Path to token cache file
        force_refresh: Force new authentication even if cached
    
    Returns:
        Authenticated Spotify client
    """
    # Check cache
    cache_key = f"{client_id}:{cache_path}"
    if not force_refresh and cache_key in _client_cache:
        return _client_cache[cache_key]
    
    # Create auth manager
    auth_manager = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=SPOTIFY_SCOPE,
        cache_path=cache_path,
        open_browser=False
    )
    
    # Try to use cached token
    token_info = auth_manager.cache_handler.get_cached_token()
    
    if token_info:
        try:
            # Check if token expired
            if auth_manager.is_token_expired(token_info):
                console.print("  [yellow]⟳ Token expired, refreshing...[/yellow]")
                token_info = auth_manager.refresh_access_token(
                    token_info["refresh_token"]
                )
            
            console.print("  [green]✓ Authenticated (using cached token)[/green]")
            client = Spotify(auth_manager=auth_manager)
            _client_cache[cache_key] = client
            return client
        
        except Exception as e:
            console.print(f"  [yellow]⚠ Cached token invalid: {e}[/yellow]")
            console.print("  [white]Starting fresh authentication...[/white]")
    
    # Perform OAuth flow
    return _perform_oauth_flow(auth_manager, cache_key)

def _perform_oauth_flow(auth_manager: SpotifyOAuth, cache_key: str) -> Spotify:
    """Handle the OAuth authentication flow"""
    console.rule("[bold cyan]SPOTIFY AUTHENTICATION[/bold cyan]")
    
    auth_url = auth_manager.get_authorize_url()
    
    console.print("\n[bold white]Steps:[/bold white]")
    console.print("  1. Open this URL in your browser:")
    console.print(f"     [bold cyan]{auth_url}[/bold cyan]")
    console.print("\n  2. Authorize the application")
    console.print("  3. Copy the FULL redirect URL from your browser")
    console.print("     (Even if it shows an error page)\n")
    
    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        try:
            redirect_response = console.input(
                f"  [bold white]Paste redirect URL (attempt {attempt}/{max_attempts}):[/bold white] "
            ).strip()
            
            if not redirect_response:
                console.print("  [red]✗ Empty input[/red]")
                continue
            
            # Extract code from URL
            code = auth_manager.parse_response_code(redirect_response)
            
            # Exchange code for token
            auth_manager.get_access_token(code, as_dict=False)
            
            console.print("  [green]✓ Authentication successful![/green]")
            
            client = Spotify(auth_manager=auth_manager)
            _client_cache[cache_key] = client
            return client
        
        except Exception as e:
            console.print(f"  [red]✗ Authentication failed: {e}[/red]")
            
            if attempt < max_attempts:
                console.print(f"  [yellow]Retrying... ({max_attempts - attempt} attempts left)[/yellow]\n")
            else:
                console.print("  [red]Max attempts reached. Exiting...[/red]")
                raise RuntimeError("Authentication failed after multiple attempts")

def clear_client_cache():
    """Clear the cached Spotify clients"""
    global _client_cache
    _client_cache.clear()
    console.print("[green]✓ Client cache cleared[/green]")
