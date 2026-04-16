#!/usr/bin/env python3
"""
Quick Start Script for RPG Maker XP Save Editor

Run this script to start the save editor web interface.
"""

import os
import sys
from pathlib import Path

# Get the directory of this script
script_dir = Path(__file__).parent.absolute()

# Change to script directory
os.chdir(script_dir)

# Add backend to path
sys.path.insert(0, str(script_dir))

print("=" * 60)
print("  RPG Maker XP Save Editor")
print("=" * 60)
print()
print("Starting server...")
print()

# Import and run the server
from backend.server import app

if __name__ == '__main__':
    print("Access the editor at: http://localhost:5000")
    print("Press Ctrl+C to stop the server")
    print()
    app.run(debug=False, host='0.0.0.0', port=5000)
