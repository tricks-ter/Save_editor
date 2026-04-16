/**
 * RPG Maker XP Save Editor - Frontend Application
 */

// State
let currentData = null;
let currentFilename = '';
let selectedPath = '';

// DOM Elements
const fileInput = document.getElementById('fileInput');
const saveBtn = document.getElementById('saveBtn');
const backupBtn = document.getElementById('backupBtn');
const downloadBtn = document.getElementById('downloadBtn');
const fileInfo = document.getElementById('fileInfo');
const dataTree = document.getElementById('dataTree');
const searchInput = document.getElementById('searchInput');
const expandAllBtn = document.getElementById('expandAllBtn');
const collapseAllBtn = document.getElementById('collapseAllBtn');
const editPath = document.getElementById('editPath');
const editValueType = document.getElementById('editValueType');
const editValue = document.getElementById('editValue');
const applyEditBtn = document.getElementById('applyEditBtn');
const cancelEditBtn = document.getElementById('cancelEditBtn');
const editMessage = document.getElementById('editMessage');
const refreshBackupsBtn = document.getElementById('refreshBackupsBtn');
const backupsList = document.getElementById('backupsList');
const statusMessage = document.getElementById('statusMessage');

// Utility Functions
function showStatus(message, isError = false) {
    statusMessage.textContent = message;
    statusMessage.style.color = isError ? '#ff9999' : '#00d9ff';
}

function showMessage(element, message, isSuccess = true) {
    element.textContent = message;
    element.className = `message ${isSuccess ? 'success' : 'error'}`;
    setTimeout(() => {
        element.className = 'message';
    }, 5000);
}

function getType(value) {
    if (value === null) return 'null';
    if (Array.isArray(value)) return 'array';
    return typeof value;
}

function formatValue(value) {
    const type = getType(value);
    if (type === 'string') return `"${value}"`;
    if (type === 'object' || type === 'array') return JSON.stringify(value);
    return String(value);
}

// Tree View Functions
function createTreeNode(key, value, path, isRoot = false) {
    const node = document.createElement('div');
    node.className = `tree-node ${isRoot ? 'root' : ''}`;
    
    const type = getType(value);
    const isExpandable = type === 'object' || type === 'array';
    
    // Toggle button for expandable nodes
    if (isExpandable) {
        const toggle = document.createElement('span');
        toggle.className = 'tree-toggle';
        toggle.textContent = '▼';
        toggle.onclick = (e) => {
            e.stopPropagation();
            const children = node.querySelector('.tree-children');
            if (children) {
                children.classList.toggle('collapsed');
                toggle.textContent = children.classList.contains('collapsed') ? '▶' : '▼';
            }
        };
        node.appendChild(toggle);
    } else {
        const spacer = document.createElement('span');
        spacer.className = 'tree-toggle';
        spacer.textContent = ' ';
        node.appendChild(spacer);
    }
    
    // Key (clickable for editing)
    const keySpan = document.createElement('span');
    keySpan.className = 'tree-key';
    keySpan.textContent = isRoot ? 'root' : key;
    keySpan.onclick = () => selectForEdit(path, value);
    node.appendChild(keySpan);
    
    // Type indicator
    const typeSpan = document.createElement('span');
    typeSpan.className = 'tree-type';
    typeSpan.textContent = `<${type}>`;
    node.appendChild(typeSpan);
    
    // Value preview for non-expandable nodes
    if (!isExpandable) {
        const valueSpan = document.createElement('span');
        valueSpan.className = 'tree-value';
        valueSpan.textContent = formatValue(value).substring(0, 50);
        node.appendChild(valueSpan);
    }
    
    // Children for expandable nodes
    if (isExpandable) {
        const children = document.createElement('div');
        children.className = 'tree-children';
        
        if (type === 'array') {
            value.forEach((item, index) => {
                const childNode = createTreeNode(index, item, `${path}.${index}`);
                children.appendChild(childNode);
            });
        } else {
            Object.keys(value).forEach(k => {
                const childNode = createTreeNode(k, value[k], `${path}.${k}`);
                children.appendChild(childNode);
            });
        }
        
        node.appendChild(children);
    }
    
    return node;
}

function renderTree(data) {
    dataTree.innerHTML = '';
    const rootNode = createTreeNode('root', data, 'root', true);
    dataTree.appendChild(rootNode);
}

function selectForEdit(path, value) {
    selectedPath = path;
    editPath.value = path;
    
    const type = getType(value);
    
    // Set appropriate input type and value
    if (type === 'boolean') {
        editValueType.value = 'boolean';
        editValue.value = value ? 'true' : 'false';
    } else if (type === 'number') {
        editValueType.value = 'number';
        editValue.value = String(value);
    } else if (type === 'object' || type === 'array') {
        editValueType.value = 'json';
        editValue.value = JSON.stringify(value, null, 2);
    } else {
        editValueType.value = 'string';
        editValue.value = String(value);
    }
    
    applyEditBtn.disabled = false;
    editMessage.className = 'message';
}

// API Functions
async function loadFile(file) {
    showStatus('Loading file...');
    
    const formData = new FormData();
    formData.append('file', file);
    
    try {
        const response = await fetch('/api/load', {
            method: 'POST',
            body: formData
        });
        
        const result = await response.json();
        
        if (result.success) {
            currentData = result.data;
            currentFilename = result.filename;
            
            fileInfo.innerHTML = `
                <strong>Loaded:</strong> ${result.filename}<br>
                <strong>Keys:</strong> ${Object.keys(result.data).length}<br>
                <strong>Status:</strong> Ready to edit
            `;
            
            renderTree(result.data);
            
            // Enable buttons
            saveBtn.disabled = false;
            backupBtn.disabled = false;
            downloadBtn.disabled = false;
            
            showStatus(`Loaded: ${result.filename}`);
        } else {
            throw new Error(result.error);
        }
    } catch (error) {
        showStatus(`Error: ${error.message}`, true);
        alert(`Failed to load file: ${error.message}`);
    }
}

async function saveChanges() {
    if (!currentData) return;
    
    showStatus('Saving changes...');
    
    try {
        const response = await fetch('/api/save', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                create_backup: true
            })
        });
        
        const result = await response.json();
        
        if (result.success) {
            showStatus('Saved successfully!');
            alert('Save file updated successfully!\nA backup has been created.');
        } else {
            throw new Error(result.error);
        }
    } catch (error) {
        showStatus(`Error: ${error.message}`, true);
        alert(`Failed to save: ${error.message}`);
    }
}

async function createBackup() {
    showStatus('Creating backup...');
    
    try {
        const response = await fetch('/api/backup', {
            method: 'POST'
        });
        
        const result = await response.json();
        
        if (result.success) {
            showStatus('Backup created!');
            loadBackups();
            alert(`Backup created:\n${result.backup_path}`);
        } else {
            throw new Error(result.error);
        }
    } catch (error) {
        showStatus(`Error: ${error.message}`, true);
        alert(`Failed to create backup: ${error.message}`);
    }
}

async function applyEdit() {
    if (!selectedPath || !currentData) return;
    
    showStatus('Applying edit...');
    
    let newValue;
    const valueType = editValueType.value;
    const rawValue = editValue.value;
    
    try {
        // Parse value based on type
        switch (valueType) {
            case 'boolean':
                newValue = rawValue.toLowerCase() === 'true';
                break;
            case 'number':
                newValue = Number(rawValue);
                if (isNaN(newValue)) throw new Error('Invalid number');
                break;
            case 'json':
                newValue = JSON.parse(rawValue);
                break;
            default:
                newValue = rawValue;
        }
        
        const response = await fetch('/api/data', {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                updates: { [selectedPath]: newValue }
            })
        });
        
        const result = await response.json();
        
        if (result.success) {
            currentData = result.data;
            renderTree(currentData);
            showMessage(editMessage, 'Change applied successfully!', true);
            showStatus('Edit applied! Remember to save your changes.');
        } else {
            throw new Error(result.error || 'Failed to apply change');
        }
    } catch (error) {
        showMessage(editMessage, `Error: ${error.message}`, false);
        showStatus(`Error: ${error.message}`, true);
    }
}

async function loadBackups() {
    try {
        const response = await fetch('/api/backups');
        const result = await response.json();
        
        if (result.success) {
            renderBackups(result.backups);
        }
    } catch (error) {
        console.error('Failed to load backups:', error);
    }
}

function renderBackups(backups) {
    if (backups.length === 0) {
        backupsList.innerHTML = '<p style="color: #888;">No backups found</p>';
        return;
    }
    
    backupsList.innerHTML = '';
    backups.forEach(backup => {
        const item = document.createElement('div');
        item.className = 'backup-item';
        
        const date = new Date(backup.modified).toLocaleString();
        
        item.innerHTML = `
            <div class="backup-info">
                <div class="backup-name">${backup.filename}</div>
                <div class="backup-meta">Size: ${(backup.size / 1024).toFixed(2)} KB | ${date}</div>
            </div>
            <div class="backup-actions">
                <button onclick="restoreBackup('${backup.path}')">Restore</button>
            </div>
        `;
        
        backupsList.appendChild(item);
    });
}

async function restoreBackup(backupPath) {
    if (!confirm('Restore this backup? This will overwrite the current file.')) return;
    
    showStatus('Restoring backup...');
    
    try {
        const response = await fetch('/api/restore', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ backup_path: backupPath })
        });
        
        const result = await response.json();
        
        if (result.success) {
            currentData = result.data;
            renderTree(currentData);
            loadBackups();
            showStatus('Backup restored!');
            alert('Backup restored successfully!');
        } else {
            throw new Error(result.error);
        }
    } catch (error) {
        showStatus(`Error: ${error.message}`, true);
        alert(`Failed to restore backup: ${error.message}`);
    }
}

async function downloadFile() {
    try {
        const response = await fetch('/api/download');
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = currentFilename || 'save.rxdata';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
        showStatus('Download started!');
    } catch (error) {
        showStatus(`Error: ${error.message}`, true);
    }
}

// Event Listeners
fileInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) {
        loadFile(file);
    }
});

saveBtn.addEventListener('click', saveChanges);
backupBtn.addEventListener('click', createBackup);
downloadBtn.addEventListener('click', downloadFile);

applyEditBtn.addEventListener('click', applyEdit);

cancelEditBtn.addEventListener('click', () => {
    editPath.value = '';
    editValue.value = '';
    applyEditBtn.disabled = true;
    editMessage.className = 'message';
    selectedPath = '';
});

editValueType.addEventListener('change', () => {
    // Re-format value when type changes
    if (selectedPath && currentData) {
        const keys = selectedPath.split('.').slice(1);
        let value = currentData;
        for (const key of keys) {
            value = value[key];
        }
        selectForEdit(selectedPath, value);
    }
});

expandAllBtn.addEventListener('click', () => {
    document.querySelectorAll('.tree-children').forEach(el => {
        el.classList.remove('collapsed');
    });
    document.querySelectorAll('.tree-toggle').forEach(el => {
        el.textContent = '▼';
    });
});

collapseAllBtn.addEventListener('click', () => {
    document.querySelectorAll('.tree-children').forEach(el => {
        el.classList.add('collapsed');
    });
    document.querySelectorAll('.tree-toggle:not(:first-child)').forEach(el => {
        el.textContent = '▶';
    });
});

searchInput.addEventListener('input', (e) => {
    const query = e.target.value.toLowerCase();
    const nodes = document.querySelectorAll('.tree-key');
    
    nodes.forEach(node => {
        const text = node.textContent.toLowerCase();
        const parent = node.closest('.tree-node');
        
        if (query === '' || text.includes(query)) {
            parent.style.display = '';
            // Expand parents
            let current = parent;
            while (current) {
                if (current.classList.contains('tree-children')) {
                    current.classList.remove('collapsed');
                }
                current = current.parentElement;
            }
        } else {
            // Simple hide - could be improved with better filtering
            // parent.style.display = 'none';
        }
    });
});

refreshBackupsBtn.addEventListener('click', loadBackups);

// Initialize
loadBackups();
showStatus('Ready - Load a .rxdata file to begin');
