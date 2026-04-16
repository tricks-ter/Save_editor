"""
Flask API Server for RPG Maker XP Save Editor

This module provides a RESTful API for the save editor backend.
Supports both .rxdata (binary) and PBS/txt (text) files.

Endpoints:
- POST /api/load - Load an .rxdata or PBS file
- GET /api/data - Get current save data
- PUT /api/data - Update save data
- POST /api/save - Save edited data
- POST /api/backup - Create backup
- GET /api/backups - List backups
- POST /api/restore - Restore backup
- GET /api/download - Download current file
"""

from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
import os
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.rxdata_editor import RPGMXPSaveEditor, PBSHandler, RXDataError

app = Flask(__name__, 
            static_folder='../frontend/static',
            template_folder='../frontend/templates')
CORS(app)

# Initialize editors
backup_dir = Path(__file__).parent.parent / 'backups'
rxdata_editor = RPGMXPSaveEditor(str(backup_dir))
pbs_handler = PBSHandler()

# Track current file type
current_file_type = None  # 'rxdata' or 'pbs'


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
    Load an .rxdata or PBS file.
    
    Request:
        - file: File upload (multipart/form-data)
        OR
        - filepath: Path to file on server
    
    Response:
        - success: Boolean
        - data: Save data (if successful)
        - error: Error message (if failed)
        - structure: Data structure overview
        - file_type: 'rxdata' or 'pbs'
    """
    global current_file_type
    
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
        
        # Determine file type by reading actual content, not just extension
        filepath_lower = filepath.lower()
        
        # Read first few bytes to detect file type
        with open(filepath, 'rb') as f:
            header = f.read(20)
        
        # Check if it's a compressed RXDATA file (zlib magic bytes)
        # Common zlib headers: 0x78 0x9C, 0x78 0x01, 0x78 0xDA
        is_compressed = False
        if len(header) >= 2:
            if (header[0] == 0x78 and header[1] in [0x9C, 0x01, 0xDA, 0x5E]):
                is_compressed = True
        
        # Also check file extension as a hint
        is_rxdata_ext = filepath_lower.endswith('.rxdata')
        is_text_ext = filepath_lower.endswith(('.txt', '.pbs', '.dat'))
        
        # Decide which handler to use
        if is_compressed and not is_text_ext:
            # Definitely an RXDATA binary file
            try:
                data = rxdata_editor.load_file(filepath)
                current_file_type = 'rxdata'
                file_type_name = 'RPG Maker XP Save (.rxdata)'
            except RXDataError as e:
                return jsonify({'success': False, 'error': f'RXData error: {str(e)}'}), 400
        else:
            # Try to load as PBS text file
            try:
                data_dict = pbs_handler.load_file(filepath)
                data = pbs_handler.to_editable_format()
                current_file_type = 'pbs'
                file_type_name = 'Pokemon Essentials PBS (.txt/.pbs)'
            except RXDataError as e:
                # If PBS loading fails and it looked like compressed data, give specific error
                if is_compressed:
                    return jsonify({
                        'success': False, 
                        'error': f'File appears to be compressed but failed to load as RXDATA: {str(e)}. '
                                f'If this is a text file, ensure it is valid UTF-8.'
                    }), 400
                else:
                    return jsonify({'success': False, 'error': f'PBS error: {str(e)}'}), 400
        
        # Build response
        response = {
            'success': True,
            'data': data,
            'file_type': current_file_type,
            'file_type_name': file_type_name,
            'filepath': filepath
        }
        
        # Add structure info
        if current_file_type == 'rxdata':
            response['structure'] = rxdata_editor.get_structure_info()
        else:
            response['structure'] = {
                'sections': list(pbs_handler.data.keys()),
                'section_count': len(pbs_handler.data)
            }
        
        return jsonify(response)

    except RXDataError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': f'Unexpected error: {str(e)}'}), 500


@app.route('/api/data', methods=['GET'])
def get_data():
    """Get current loaded save data."""
    global current_file_type
    
    if current_file_type == 'rxdata':
        if rxdata_editor.current_data is None:
            return jsonify({'success': False, 'error': 'No file loaded'}), 400
        
        return jsonify({
            'success': True,
            'data': rxdata_editor.current_data,
            'file_type': current_file_type
        })
    elif current_file_type == 'pbs':
        if not pbs_handler.data:
            return jsonify({'success': False, 'error': 'No file loaded'}), 400
        
        return jsonify({
            'success': True,
            'data': pbs_handler.to_editable_format(),
            'file_type': current_file_type
        })
    else:
        return jsonify({'success': False, 'error': 'No file loaded'}), 400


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
    global current_file_type
    
    if current_file_type == 'rxdata':
        if rxdata_editor.current_data is None:
            return jsonify({'success': False, 'error': 'No file loaded'}), 400
        
        try:
            data = request.json
            updates = data.get('updates', {})
            
            if not updates:
                return jsonify({'success': False, 'error': 'No updates provided'}), 400
            
            updated_paths = []
            failed_paths = []
            
            for path, value in updates.items():
                if rxdata_editor.update_value(path, value):
                    updated_paths.append(path)
                else:
                    failed_paths.append(path)
            
            return jsonify({
                'success': len(failed_paths) == 0,
                'data': rxdata_editor.current_data,
                'updated': updated_paths,
                'failed': failed_paths
            })
            
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
    
    elif current_file_type == 'pbs':
        if not pbs_handler.data:
            return jsonify({'success': False, 'error': 'No file loaded'}), 400
        
        try:
            data = request.json
            updates = data.get('updates', {})
            
            if not updates:
                return jsonify({'success': False, 'error': 'No updates provided'}), 400
            
            updated_paths = []
            failed_paths = []
            
            for path, value in updates.items():
                if pbs_handler.update_value(path, value):
                    updated_paths.append(path)
                else:
                    failed_paths.append(path)
            
            return jsonify({
                'success': len(failed_paths) == 0,
                'data': pbs_handler.to_editable_format(),
                'updated': updated_paths,
                'failed': failed_paths
            })
            
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500
    
    else:
        return jsonify({'success': False, 'error': 'No file loaded'}), 400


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
    global current_file_type
    
    if current_file_type == 'rxdata':
        if rxdata_editor.current_data is None:
            return jsonify({'success': False, 'error': 'No file loaded'}), 400
        
        try:
            data = request.json or {}
            filepath = data.get('filepath')
            create_backup = data.get('create_backup', True)
            
            saved_path = rxdata_editor.save_file(filepath, create_backup)
            
            response = {
                'success': True,
                'filepath': saved_path
            }
            
            return jsonify(response)
            
        except RXDataError as e:
            return jsonify({'success': False, 'error': str(e)}), 400
        except Exception as e:
            return jsonify({'success': False, 'error': f'Unexpected error: {str(e)}'}), 500
    
    elif current_file_type == 'pbs':
        if not pbs_handler.data:
            return jsonify({'success': False, 'error': 'No file loaded'}), 400
        
        try:
            data = request.json or {}
            filepath = data.get('filepath')
            
            saved_path = pbs_handler.save_file(filepath)
            
            response = {
                'success': True,
                'filepath': saved_path
            }
            
            return jsonify(response)
            
        except RXDataError as e:
            return jsonify({'success': False, 'error': str(e)}), 400
        except Exception as e:
            return jsonify({'success': False, 'error': f'Unexpected error: {str(e)}'}), 500
    
    else:
        return jsonify({'success': False, 'error': 'No file loaded'}), 400


@app.route('/api/backup', methods=['POST'])
def create_backup():
    """Create a backup of the current file."""
    global current_file_type
    
    if current_file_type == 'rxdata':
        if rxdata_editor.current_file is None:
            return jsonify({'success': False, 'error': 'No file loaded'}), 400
        
        try:
            backup_path = rxdata_editor.create_backup()
            return jsonify({
                'success': True,
                'backup_path': backup_path
            })
        except RXDataError as e:
            return jsonify({'success': False, 'error': str(e)}), 400
    
    elif current_file_type == 'pbs':
        if not pbs_handler.data:
            return jsonify({'success': False, 'error': 'No file loaded'}), 400
        
        # For PBS files, create a text backup using the rxdata_editor's backup functionality
        try:
            content = pbs_handler._format_pbs().encode('utf-8')
            from backend.rxdata_editor import RPGMXPSaveEditor
            import os
            backup_dir = Path(__file__).parent.parent / 'backups'
            original_name = Path(pbs_handler.file_path).name if pbs_handler.file_path else 'pbs_file.txt'
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"{original_name}.{timestamp}.bak"
            backup_path = backup_dir / backup_name
            
            with open(backup_path, 'wb') as f:
                f.write(content)
            
            return jsonify({
                'success': True,
                'backup_path': str(backup_path)
            })
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 400
    
    else:
        return jsonify({'success': False, 'error': 'No file loaded'}), 400


@app.route('/api/backups', methods=['GET'])
def list_backups():
    """List all available backups."""
    try:
        from backend.rxdata_editor import backup_manager
        backups = backup_manager.list_backups()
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
    global current_file_type
    
    try:
        from backend.rxdata_editor import backup_manager
        
        data = request.json
        backup_path = data.get('backup_path')
        target_path = data.get('target_path')
        
        if not backup_path:
            return jsonify({'success': False, 'error': 'No backup path provided'}), 400
        
        # Determine backup type from filename
        backup_name = Path(backup_path).name
        
        if backup_name.endswith('.rxdata.bak') or '.rxdata.' in backup_name:
            # RXData backup
            restored_path = rxdata_editor.restore_backup(backup_path, target_path)
            current_file_type = 'rxdata'
            
            return jsonify({
                'success': True,
                'filepath': restored_path,
                'data': rxdata_editor.current_data,
                'file_type': current_file_type
            })
        else:
            # PBS backup - restore and reload
            if not target_path:
                target_path = pbs_handler.file_path
            
            backup_manager.restore_backup(backup_path, str(target_path))
            pbs_handler.load_file(str(target_path))
            current_file_type = 'pbs'
            
            return jsonify({
                'success': True,
                'filepath': str(target_path),
                'data': pbs_handler.to_editable_format(),
                'file_type': current_file_type
            })
        
    except RXDataError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/download', methods=['GET'])
def download_file():
    """Download the current save file."""
    global current_file_type
    
    if current_file_type == 'rxdata':
        if rxdata_editor.current_file is None or not rxdata_editor.current_file.exists():
            return jsonify({'success': False, 'error': 'No file available'}), 400
        
        return send_file(
            rxdata_editor.current_file,
            as_attachment=True,
            download_name=rxdata_editor.current_file.name
        )
    
    elif current_file_type == 'pbs':
        if pbs_handler.file_path is None or not pbs_handler.file_path.exists():
            return jsonify({'success': False, 'error': 'No file available'}), 400
        
        return send_file(
            pbs_handler.file_path,
            as_attachment=True,
            download_name=pbs_handler.file_path.name
        )
    
    else:
        return jsonify({'success': False, 'error': 'No file available'}), 400


if __name__ == '__main__':
    print("Starting RPG Maker XP Save Editor Server...")
    print("Access the editor at: http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)
