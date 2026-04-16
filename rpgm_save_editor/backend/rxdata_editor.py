"""
RPG Maker XP Save File Editor - Backend Module

This module handles reading, parsing, editing, and writing .rxdata files.
.rxdata files use zlib compression + marshal serialization.

Modules used:
- marshal: For serializing/deserializing Python objects (built-in Python module)
- zlib: For compression/decompression (built-in Python module)
- os, shutil: For file operations and backup management
- datetime: For timestamp generation
- json: For JSON conversion of data structures

Documentation references:
- marshal: https://docs.python.org/3.12/library/marshal.html
- zlib: https://docs.python.org/3.12/library/zlib.html
"""

import marshal
import zlib
import os
import shutil
import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path


class RXDataError(Exception):
    """Custom exception for RXData file errors."""
    pass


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
