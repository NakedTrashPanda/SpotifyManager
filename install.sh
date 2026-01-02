#!/bin/bash

# Spotify Manager Installation Script

echo "╔════════════════════════════════════════╗"
echo "║   🎵 Spotify Manager Installer 🎵    ║"
echo "╚════════════════════════════════════════╝"
echo ""

# Check Python version
echo "→ Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
required_version="3.7"

if [ -z "$python_version" ]; then
    echo "✗ Error: Python 3 is not installed"
    echo "  Please install Python 3.7 or higher"
    exit 1
fi

echo "✓ Found Python $python_version"

# Check pip
echo ""
echo "→ Checking pip..."
if ! command -v pip3 &> /dev/null; then
    echo "✗ Error: pip3 is not installed"
    echo "  Please install pip3"
    exit 1
fi

echo "✓ pip3 is available"

# Install dependencies
echo ""
echo "→ Installing dependencies..."
echo "  This may take a minute..."

if pip3 install -r requirements.txt --user --quiet; then
    echo "✓ Dependencies installed successfully"
else
    echo "✗ Failed to install dependencies"
    echo "  Try running: pip3 install -r requirements.txt --user"
    exit 1
fi

# Create necessary directories
echo ""
echo "→ Creating directories..."
mkdir -p .cache logs
echo "✓ Directories created"

# Success message
echo ""
echo "╔════════════════════════════════════════╗"
echo "║        ✓ Installation Complete!       ║"
echo "╚════════════════════════════════════════╝"
echo ""
echo "To run the application:"
echo "  python3 main.py"
echo ""
echo "First-time setup:"
echo "  1. You'll need Spotify Client ID & Secret"
echo "  2. Get them from: https://developer.spotify.com/dashboard"
echo "  3. Set redirect URI to: http://127.0.0.1:8000/callback"
echo ""