"""
Flask API Server for RPG Maker XP Save Editor

This module provides a RESTful API for the save editor backend.
Endpoints:
- POST /api/load - Load an .rxdata file
- GET /api/data - Get current save data
- PUT /api/data - Update save data
- POST /api/save - Save edited data
- POST /api/backup - Create backup
- GET /api/backups - List backups
- POST /api/restore - Restore backup
"""

from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
import os
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.rxdata_editor import RPGMXPSaveEditor, RXDataError

app = Flask(__name__, 
            static_folder='../frontend/static',
            template_folder='../frontend/templates')
CORS(app)

# Initialize editor with backup directory
backup_dir = Path(__file__).parent.parent / 'backups'
editor = RPGMXPSaveEditor(str(backup_dir))


@app.route('/')
def index():
    """Serve the main HTML page."""
    return send_from_directory(app.template_folder, 'index.html')


@app.route('/static/<path:filename>')
def serve_static(filename):
    """Serve static files (CSS, JS)."""
    return send_from_directory(app.static_folder, filename)


@app.route('/api/load', methods=['POST'])
def load_file():
    """
    Load an .rxdata file.
    
    Request:
        - file: File upload (multipart/form-data)
        OR
        - filepath: Path to file on server
    
    Response:
        - success: Boolean
        - data: Save data (if successful)
        - error: Error message (if failed)
        - structure: Data structure overview
    """
    try:
        # Check for file upload
        if 'file' in request.files:
            uploaded_file = request.files['file']
            if uploaded_file.filename == '':
                return jsonify({'success': False, 'error': 'No file selected'}), 400
            
            # Save uploaded file temporarily
            temp_path = Path(backup_dir) / f"temp_{uploaded_file.filename}"
            uploaded_file.save(str(temp_path))
            filepath = str(temp_path)
        elif 'filepath' in request.json:
            filepath = request.json['filepath']
        else:
            return jsonify({'success': False, 'error': 'No file provided'}), 400
        
        # Load the file
        data = editor.load_file(filepath)
        structure = editor.get_structure()
        
        return jsonify({
            'success': True,
            'data': data,
            'structure': structure,
            'filename': os.path.basename(filepath)
        })
        
    except RXDataError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': f'Unexpected error: {str(e)}'}), 500


@app.route('/api/data', methods=['GET'])
def get_data():
    """Get current loaded save data."""
    if editor.current_data is None:
        return jsonify({'success': False, 'error': 'No file loaded'}), 400
    
    return jsonify({
        'success': True,
        'data': editor.current_data
    })


@app.route('/api/data', methods=['PUT'])
def update_data():
    """
    Update specific values in the save data.
    
    Request JSON:
        {
            "updates": {
                "path.to.value1": new_value1,
                "path.to.value2": new_value2
            }
        }
    
    Response:
        - success: Boolean
        - data: Updated data
        - updated: List of successfully updated paths
    """
    if editor.current_data is None:
        return jsonify({'success': False, 'error': 'No file loaded'}), 400
    
    try:
        data = request.json
        updates = data.get('updates', {})
        
        if not updates:
            return jsonify({'success': False, 'error': 'No updates provided'}), 400
        
        updated_paths = []
        failed_paths = []
        
        for path, value in updates.items():
            if editor.update_value(path, value):
                updated_paths.append(path)
            else:
                failed_paths.append(path)
        
        return jsonify({
            'success': len(failed_paths) == 0,
            'data': editor.current_data,
            'updated': updated_paths,
            'failed': failed_paths
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/save', methods=['POST'])
def save_file():
    """
    Save the edited data.
    
    Request JSON (optional):
        - filepath: New filepath (uses original if not specified)
        - create_backup: Boolean (default: True)
    
    Response:
        - success: Boolean
        - filepath: Path to saved file
        - backup_path: Path to backup (if created)
    """
    if editor.current_data is None:
        return jsonify({'success': False, 'error': 'No file loaded'}), 400
    
    try:
        data = request.json or {}
        filepath = data.get('filepath')
        create_backup = data.get('create_backup', True)
        
        saved_path = editor.save_file(filepath, create_backup)
        
        response = {
            'success': True,
            'filepath': saved_path
        }
        
        return jsonify(response)
        
    except RXDataError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': f'Unexpected error: {str(e)}'}), 500


@app.route('/api/backup', methods=['POST'])
def create_backup():
    """Create a backup of the current file."""
    if editor.current_file is None:
        return jsonify({'success': False, 'error': 'No file loaded'}), 400
    
    try:
        backup_path = editor.create_backup()
        return jsonify({
            'success': True,
            'backup_path': backup_path
        })
    except RXDataError as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@app.route('/api/backups', methods=['GET'])
def list_backups():
    """List all available backups."""
    try:
        backups = editor.list_backups()
        return jsonify({
            'success': True,
            'backups': backups
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/restore', methods=['POST'])
def restore_backup():
    """
    Restore a backup file.
    
    Request JSON:
        - backup_path: Path to backup file
        - target_path: Optional target path (restores to original if not specified)
    
    Response:
        - success: Boolean
        - filepath: Path to restored file
        - data: Restored data
    """
    try:
        data = request.json
        backup_path = data.get('backup_path')
        target_path = data.get('target_path')
        
        if not backup_path:
            return jsonify({'success': False, 'error': 'No backup path provided'}), 400
        
        restored_path = editor.restore_backup(backup_path, target_path)
        
        return jsonify({
            'success': True,
            'filepath': restored_path,
            'data': editor.current_data
        })
        
    except RXDataError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/download', methods=['GET'])
def download_file():
    """Download the current save file."""
    if editor.current_file is None or not editor.current_file.exists():
        return jsonify({'success': False, 'error': 'No file available'}), 400
    
    return send_file(
        editor.current_file,
        as_attachment=True,
        download_name=editor.current_file.name
    )


if __name__ == '__main__':
    print("Starting RPG Maker XP Save Editor Server...")
    print("Access the editor at: http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)
