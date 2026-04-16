# RPG Maker XP Save Editor

A web-based GUI for editing RPG Maker XP (.rxdata) save files, similar to saveeditor.online but running locally on your machine.

## Features

- 🎮 **Edit .rxdata save files** - Full support for RPG Maker XP save format
- 📦 **Automatic Backups** - Create backups before editing
- 🔄 **Restore Backups** - Easily restore from previous versions
- 🌳 **Tree View Explorer** - Navigate complex save data structures
- ✏️ **Inline Editing** - Edit values directly in the browser
- 💾 **Save & Download** - Save changes and download edited files
- 🔍 **Search** - Quickly find keys in large save files

## Architecture

```
rpgm_save_editor/
├── backend/
│   ├── rxdata_editor.py    # Core .rxdata parsing/editing logic
│   └── server.py           # Flask REST API server
├── frontend/
│   ├── templates/
│   │   └── index.html      # Main HTML page
│   └── static/
│       ├── style.css       # Styling
│       └── app.js          # Frontend JavaScript
├── backups/                 # Backup storage directory
└── README.md
```

## Technical Details

### .rxdata Format
RPG Maker XP uses `.rxdata` files which consist of:
1. **Marshal serialization** - Python's `marshal` module serializes game data
2. **Zlib compression** - The serialized data is compressed using `zlib`

### Modules Used
- **marshal** (Python built-in): Serializes/deserializes Python objects
  - Documentation: https://docs.python.org/3.12/library/marshal.html
- **zlib** (Python built-in): Compression/decompression
  - Documentation: https://docs.python.org/3.12/library/zlib.html
- **Flask**: Web server and REST API
- **Flask-CORS**: Cross-origin resource sharing support

## Installation

1. **Install dependencies:**
```bash
pip install flask flask-cors
```

2. **Navigate to the project directory:**
```bash
cd rpgm_save_editor
```

3. **Start the server:**
```bash
python backend/server.py
```

4. **Open your browser:**
```
http://localhost:5000
```

## Usage

### Loading a Save File
1. Click "📁 Load Save File" button
2. Select your `.rxdata` file (typically `Save1.rxdata`, `Save2.rxdata`, or `Save3.rxdata`)
3. The save data will be displayed in the tree view

### Editing Values
1. Click on any key in the tree view to select it for editing
2. Modify the value in the "Edit Value" panel
3. Choose the appropriate type (String, Number, Boolean, JSON)
4. Click "Apply Change"
5. **Important:** Click "💾 Save Changes" to persist your edits

### Common Edits
- **Gold**: `gold` → Set to desired amount
- **Party Level**: `party_members.0.level` → Set character level
- **HP/MP**: `party_members.0.hp` or `party_members.0.mp`
- **Switches**: `switches.<id>` → true/false
- **Variables**: `variables.<id>` → numeric value

### Backups
- Click "📦 Create Backup" to manually create a backup
- Backups are automatically created when saving
- View and restore backups in the "Backups" panel

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/load` | POST | Load an .rxdata file |
| `/api/data` | GET | Get current save data |
| `/api/data` | PUT | Update specific values |
| `/api/save` | POST | Save edited data |
| `/api/backup` | POST | Create backup |
| `/api/backups` | GET | List all backups |
| `/api/restore` | POST | Restore a backup |
| `/api/download` | GET | Download current file |

## Example: Programmatic Usage

```python
from backend.rxdata_editor import RPGMXPSaveEditor

# Initialize editor
editor = RPGMXPSaveEditor(backup_dir="backups")

# Load save file
data = editor.load_file("Save1.rxdata")

# Edit values
editor.update_value("gold", 99999)
editor.update_value("party_members.0.level", 99)
editor.update_value("party_members.0.hp", 9999)

# Save with automatic backup
editor.save_file()
```

## Safety Notes

⚠️ **Always backup your original save files before editing!**
- The editor creates automatic backups, but it's good practice to keep originals
- Test edited saves in-game to ensure they work correctly
- Some games may have checksums or validation that could detect edits

## Troubleshooting

### File won't load
- Ensure it's a valid RPG Maker XP .rxdata file
- Check that the file isn't corrupted

### Changes don't appear in-game
- Make sure you clicked "Save Changes"
- Check that the game is reading the correct save file
- Some games validate save data and may reject heavily modified saves

### Server won't start
- Ensure Flask is installed: `pip install flask flask-cors`
- Check if port 5000 is already in use

## License

MIT License - Feel free to modify and distribute.

## Credits

Built with:
- Python 3.x
- Flask
- marshal (Python standard library)
- zlib (Python standard library)
