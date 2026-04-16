"""
RPG Maker XP Save File Editor - Backend Module

This module handles reading, parsing, editing, and writing .rxdata files and PBS text files.
.rxdata files use zlib compression + marshal serialization.
PBS files are plain text configuration files used by Pokemon Essentials.

Modules used:
- marshal: For serializing/deserializing Python objects (built-in Python module)
- zlib: For compression/decompression (built-in Python module)
- os, shutil: For file operations and backup management
- datetime: For timestamp generation
- json: For JSON conversion of data structures
- re: For regex parsing of PBS files

Documentation references:
- marshal: https://docs.python.org/3.12/library/marshal.html
- zlib: https://docs.python.org/3.12/library/zlib.html
"""

import marshal
import zlib
import os
import shutil
import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path


class RXDataError(Exception):
    """Custom exception for RXData file errors."""
    pass


class PBSHandler:
    """
    Handler for Pokemon Essentials PBS (Plain Text Data) files.
    
    PBS format example:
    #-------------------------------
    [REPEL]
    Name = Repel
    NamePlural = Repels
    Pocket = 1
    Price = 400
    #-------------------------------
    [SUPERREPEL]
    Name = Super Repel
    NamePlural = Super Repels
    Pocket = 1
    Price = 700
    #-------------------------------
    """
    
    def __init__(self):
        self.data: Dict[str, Dict[str, Any]] = {}
        self.file_path: Optional[Path] = None
        self.raw_content: str = ""
    
    def load_file(self, filepath: str) -> Dict[str, Dict[str, Any]]:
        """
        Load a PBS text file.
        
        Args:
            filepath: Path to the .txt or .pbs file
            
        Returns:
            Dictionary with section names as keys and key-value dicts as values
            
        Raises:
            RXDataError: If file cannot be read
        """
        filepath = Path(filepath)
        
        if not filepath.exists():
            raise RXDataError(f"File not found: {filepath}")
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            self.raw_content = content
            self.file_path = filepath
            self.data = self._parse_pbs(content)
            
            return self.data
            
        except IOError as e:
            raise RXDataError(f"IO error reading file: {e}")
    
    def _parse_pbs(self, content: str) -> Dict[str, Dict[str, Any]]:
        """
        Parse PBS format content.
        
        Args:
            content: Raw file content
            
        Returns:
            Parsed data structure
        """
        result = {}
        current_section = None
        current_data = {}
        
        for line in content.split('\n'):
            line = line.strip()
            
            # Skip empty lines and comments
            if not line or line.startswith('#'):
                continue
            
            # Section header [SECTION_NAME]
            section_match = re.match(r'^\[([A-Z0-9_]+)\]$', line, re.IGNORECASE)
            if section_match:
                # Save previous section
                if current_section:
                    result[current_section] = current_data
                
                current_section = section_match.group(1)
                current_data = {}
                continue
            
            # Key = Value pair
            if '=' in line and current_section:
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip()
                
                # Parse value type
                current_data[key] = self._parse_value(value)
        
        # Save last section
        if current_section:
            result[current_section] = current_data
        
        return result
    
    def _parse_value(self, value: str) -> Any:
        """
        Parse a string value into appropriate Python type.
        
        Args:
            value: String value
            
        Returns:
            Typed value (int, float, bool, list, or str)
        """
        # Boolean
        if value.lower() == 'true':
            return True
        elif value.lower() == 'false':
            return False
        
        # Integer
        try:
            return int(value)
        except ValueError:
            pass
        
        # Float
        try:
            return float(value)
        except ValueError:
            pass
        
        # Comma-separated list (common in PBS files)
        if ',' in value and not value.startswith('"'):
            parts = [p.strip() for p in value.split(',')]
            # Try to convert each part
            parsed_parts = []
            for part in parts:
                try:
                    parsed_parts.append(int(part))
                except ValueError:
                    try:
                        parsed_parts.append(float(part))
                    except ValueError:
                        parsed_parts.append(part)
            return parsed_parts
        
        # Quoted string
        if value.startswith('"') and value.endswith('"'):
            return value[1:-1]
        
        # Plain string
        return value
    
    def save_file(self, filepath: Optional[str] = None) -> str:
        """
        Save data back to PBS format.
        
        Args:
            filepath: Optional path to save to (uses original if None)
            
        Returns:
            Formatted PBS content
            
        Raises:
            RXDataError: If no data loaded or cannot write
        """
        if not self.data:
            raise RXDataError("No data to save")
        
        target = Path(filepath) if filepath else self.file_path
        if not target:
            raise RXDataError("No target file specified")
        
        content = self._format_pbs()
        
        try:
            with open(target, 'w', encoding='utf-8') as f:
                f.write(content)
            return content
        except IOError as e:
            raise RXDataError(f"IO error writing file: {e}")
    
    def _format_pbs(self) -> str:
        """
        Format data as PBS content.
        
        Returns:
            PBS formatted string
        """
        lines = []
        
        for section, data in self.data.items():
            lines.append("#-------------------------------")
            lines.append(f"[{section}]")
            
            for key, value in data.items():
                formatted_value = self._format_value(value)
                lines.append(f"{key} = {formatted_value}")
        
        return '\n'.join(lines)
    
    def _format_value(self, value: Any) -> str:
        """
        Format a Python value as PBS string.
        
        Args:
            value: Python value
            
        Returns:
            PBS formatted string
        """
        if isinstance(value, bool):
            return 'true' if value else 'false'
        elif isinstance(value, list):
            return ','.join(str(v) for v in value)
        elif isinstance(value, str):
            # Quote if contains spaces or special chars
            if ' ' in value or ',' in value or '=' in value:
                return f'"{value}"'
            return value
        else:
            return str(value)
    
    def update_value(self, path: str, value: Any) -> bool:
        """
        Update a value in the PBS data.
        
        Path format: "SECTION.key" (e.g., "REPEL.Price")
        
        Args:
            path: Dot-separated path to the value
            value: New value
            
        Returns:
            True if successful
        """
        if '.' not in path:
            return False
        
        parts = path.split('.', 1)
        section = parts[0]
        key = parts[1]
        
        if section not in self.data:
            self.data[section] = {}
        
        self.data[section][key] = value
        return True
    
    def get_data(self) -> Dict[str, Dict[str, Any]]:
        """Get current data."""
        return self.data
    
    def to_editable_format(self) -> Dict[str, Any]:
        """
        Convert data to frontend-editable format.
        
        Returns:
            Dictionary suitable for JSON serialization
        """
        return {
            'type': 'pbs',
            'file': str(self.file_path) if self.file_path else '',
            'sections': list(self.data.keys()),
            'data': self.data
        }


class RPGMXPSaveEditor:
    """
    Editor for RPG Maker XP .rxdata save files.
    
    The .rxdata format consists of:
    1. Marshal-serialized Python objects
    2. Compressed with zlib
    
    This class provides methods to:
    - Load and decompress .rxdata files
    - Convert data to editable JSON-compatible format
    - Apply edits to the save data
    - Compress and write back to .rxdata format
    - Create backups before editing
    """
    
    def __init__(self, backup_dir: str = "backups"):
        """
        Initialize the save editor.
        
        Args:
            backup_dir: Directory to store backup files
        """
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.current_data: Optional[Dict[str, Any]] = None
        self.current_file: Optional[Path] = None
        self.original_compressed: Optional[bytes] = None
        
    def load_file(self, filepath: str) -> Dict[str, Any]:
        """
        Load and decompress an .rxdata file.
        
        Args:
            filepath: Path to the .rxdata file
            
        Returns:
            Dictionary containing the save data
            
        Raises:
            RXDataError: If the file cannot be read or parsed
        """
        filepath = Path(filepath)
        
        if not filepath.exists():
            raise RXDataError(f"File not found: {filepath}")
        
        try:
            # Read the compressed data
            with open(filepath, 'rb') as f:
                compressed_data = f.read()
            
            self.original_compressed = compressed_data
            
            # Decompress using zlib
            try:
                decompressed_data = zlib.decompress(compressed_data)
            except zlib.error as e:
                raise RXDataError(f"Failed to decompress file: {e}")
            
            # Deserialize using marshal
            try:
                data = marshal.loads(decompressed_data)
            except Exception as e:
                raise RXDataError(f"Failed to parse marshal data: {e}")
            
            # Store current state
            self.current_data = self._convert_to_editable(data)
            self.current_file = filepath
            
            return self.current_data
            
        except IOError as e:
            raise RXDataError(f"IO error reading file: {e}")
    
    def _convert_to_editable(self, obj: Any) -> Any:
        """
        Convert marshal objects to JSON-editable format.
        
        Marshal can contain types that aren't directly JSON serializable.
        This method converts them to compatible types.
        
        Args:
            obj: Object to convert
            
        Returns:
            JSON-compatible object
        """
        if obj is None:
            return None
        elif isinstance(obj, bool):
            return obj
        elif isinstance(obj, int):
            return obj
        elif isinstance(obj, float):
            return obj
        elif isinstance(obj, str):
            # Handle potential encoding issues
            try:
                return obj
            except:
                return repr(obj)
        elif isinstance(obj, bytes):
            # Convert bytes to base64 or hex string for editing
            return {'__type__': 'bytes', '__value__': obj.hex()}
        elif isinstance(obj, (list, tuple)):
            return [self._convert_to_editable(item) for item in obj]
        elif isinstance(obj, dict):
            return {str(k): self._convert_to_editable(v) for k, v in obj.items()}
        else:
            # For any other type, convert to string representation
            return {'__type__': type(obj).__name__, '__value__': str(obj)}
    
    def _convert_from_editable(self, obj: Any) -> Any:
        """
        Convert edited JSON data back to marshal-compatible format.
        
        Args:
            obj: Edited object
            
        Returns:
            Marshal-compatible object
        """
        if obj is None:
            return None
        elif isinstance(obj, bool):
            return obj
        elif isinstance(obj, int):
            return obj
        elif isinstance(obj, float):
            return obj
        elif isinstance(obj, str):
            return obj
        elif isinstance(obj, dict):
            # Check if it's a special type marker
            if '__type__' in obj and '__value__' in obj:
                if obj['__type__'] == 'bytes':
                    return bytes.fromhex(obj['__value__'])
                # For other types, try to preserve as-is or convert appropriately
                return obj['__value__']
            else:
                # Regular dictionary - need to convert keys back if they were numeric
                result = {}
                for k, v in obj.items():
                    # Try to convert numeric keys back to integers
                    try:
                        key = int(k)
                    except (ValueError, TypeError):
                        key = k
                    result[key] = self._convert_from_editable(v)
                return result
        elif isinstance(obj, list):
            return [self._convert_from_editable(item) for item in obj]
        else:
            return obj
    
    def create_backup(self, filepath: Optional[str] = None) -> str:
        """
        Create a backup of the current file.
        
        Args:
            filepath: Optional filepath if not already loaded
            
        Returns:
            Path to the backup file
        """
        if filepath:
            source = Path(filepath)
        elif self.current_file:
            source = self.current_file
        else:
            raise RXDataError("No file loaded to backup")
        
        if not source.exists():
            raise RXDataError(f"Source file not found: {source}")
        
        # Generate backup filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"{source.stem}_backup_{timestamp}{source.suffix}"
        backup_path = self.backup_dir / backup_name
        
        # Copy the original file
        shutil.copy2(source, backup_path)
        
        return str(backup_path)
    
    def get_data(self) -> Optional[Dict[str, Any]]:
        """Get the current loaded data."""
        return self.current_data
    
    def update_value(self, path: str, value: Any) -> bool:
        """
        Update a value in the save data using a dot-notation path.
        
        Args:
            path: Dot-notation path to the value (e.g., "party_members.0.level")
            value: New value to set
            
        Returns:
            True if successful, False otherwise
        """
        if self.current_data is None:
            return False
        
        try:
            parts = path.split('.')
            current = self.current_data
            
            # Navigate to the parent of the target
            for i, part in enumerate(parts[:-1]):
                if isinstance(current, dict):
                    # Try integer key first for dict
                    try:
                        int_key = int(part)
                        if int_key in current:
                            current = current[int_key]
                        elif part in current:
                            current = current[part]
                        else:
                            return False
                    except (ValueError, TypeError):
                        if part in current:
                            current = current[part]
                        else:
                            return False
                elif isinstance(current, list):
                    index = int(part)
                    current = current[index]
                else:
                    return False
            
            # Set the final value
            final_key = parts[-1]
            if isinstance(current, dict):
                try:
                    int_key = int(final_key)
                    if int_key in current:
                        current[int_key] = value
                    else:
                        current[final_key] = value
                except (ValueError, TypeError):
                    current[final_key] = value
            elif isinstance(current, list):
                index = int(final_key)
                current[index] = value
            else:
                return False
            
            return True
            
        except (KeyError, IndexError, ValueError, TypeError) as e:
            return False
    
    def save_file(self, filepath: Optional[str] = None, create_backup: bool = True) -> str:
        """
        Save the edited data back to an .rxdata file.
        
        Args:
            filepath: Optional filepath (uses original if not specified)
            create_backup: Whether to create a backup before saving
            
        Returns:
            Path to the saved file
        """
        if self.current_data is None:
            raise RXDataError("No data loaded to save")
        
        target = Path(filepath) if filepath else self.current_file
        if target is None:
            raise RXDataError("No target file specified")
        
        # Create backup if requested
        if create_backup and self.current_file and self.current_file.exists():
            self.create_backup()
        
        # Convert data back to marshal-compatible format
        marshal_data = self._convert_from_editable(self.current_data)
        
        # Serialize with marshal
        try:
            serialized = marshal.dumps(marshal_data)
        except ValueError as e:
            raise RXDataError(f"Failed to serialize data: {e}")
        
        # Compress with zlib
        compressed = zlib.compress(serialized)
        
        # Write to file
        try:
            with open(target, 'wb') as f:
                f.write(compressed)
            
            self.current_file = target
            return str(target)
            
        except IOError as e:
            raise RXDataError(f"Failed to write file: {e}")
    
    def get_structure(self, obj: Optional[Any] = None, max_depth: int = 5, current_depth: int = 0) -> Any:
        """
        Get the structure of the save data for display purposes.
        
        Args:
            obj: Object to analyze (uses current_data if None)
            max_depth: Maximum depth to traverse
            current_depth: Current recursion depth
            
        Returns:
            Structure description
        """
        if obj is None:
            obj = self.current_data
        
        if obj is None or current_depth >= max_depth:
            return {"type": type(obj).__name__}
        
        if isinstance(obj, dict):
            structure = {"type": "dict", "size": len(obj), "children": {}}
            for key, value in list(obj.items())[:20]:  # Limit to first 20 keys
                structure["children"][str(key)] = self.get_structure(
                    value, max_depth, current_depth + 1
                )
            return structure
        elif isinstance(obj, list):
            structure = {"type": "list", "size": len(obj)}
            if len(obj) > 0 and current_depth < max_depth - 1:
                structure["sample"] = self.get_structure(
                    obj[0], max_depth, current_depth + 1
                )
            return structure
        else:
            return {"type": type(obj).__name__, "value": str(obj)[:100]}
    
    def list_backups(self) -> List[Dict[str, str]]:
        """
        List all backup files.
        
        Returns:
            List of backup file information
        """
        backups = []
        for backup in sorted(self.backup_dir.glob("*.rxdata")):
            stat = backup.stat()
            backups.append({
                "filename": backup.name,
                "path": str(backup),
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat()
            })
        return backups
    
    def restore_backup(self, backup_path: str, target_path: Optional[str] = None) -> str:
        """
        Restore a backup file.
        
        Args:
            backup_path: Path to the backup file
            target_path: Path to restore to (original location if not specified)
            
        Returns:
            Path to restored file
        """
        backup = Path(backup_path)
        if not backup.exists():
            raise RXDataError(f"Backup file not found: {backup_path}")
        
        # Determine target path
        if target_path:
            target = Path(target_path)
        else:
            # Extract original filename from backup name
            # Format: name_backup_YYYYMMDD_HHMMSS.rxdata
            parts = backup.stem.rsplit('_backup_', 1)
            if len(parts) == 2:
                original_name = parts[0] + backup.suffix
                target = backup.parent.parent / original_name
            else:
                target = backup.parent / backup.stem.replace('_backup_', '')
        
        # Restore the backup
        shutil.copy2(backup, target)
        
        # Reload the restored file
        self.load_file(str(target))
        
        return str(target)


# Convenience functions for simple usage
def load_rxdata(filepath: str) -> Dict[str, Any]:
    """Load an .rxdata file and return its contents."""
    editor = RPGMXPSaveEditor()
    return editor.load_file(filepath)


def save_rxdata(filepath: str, data: Dict[str, Any]) -> None:
    """Save data to an .rxdata file."""
    editor = RPGMXPSaveEditor()
    editor.current_data = data
    editor.save_file(filepath, create_backup=False)


def edit_rxdata(filepath: str, updates: Dict[str, Any]) -> Dict[str, Any]:
    """
    Load, edit, and save an .rxdata file.
    
    Args:
        filepath: Path to the .rxdata file
        updates: Dictionary of path:value pairs to update
        
    Returns:
        Updated data
    """
    editor = RPGMXPSaveEditor()
    editor.load_file(filepath)
    
    for path, value in updates.items():
        editor.update_value(path, value)
    
    editor.save_file()
    return editor.get_data()
