/**
 * Asset Catalog Web Viewer
 * BlenderController
 */

// ============================================
// State
// ============================================
const state = {
    assets: [],
    totalAssets: 0,
    currentPage: 1,
    perPage: 50,
    totalPages: 1,
    searchQuery: '',
    extensionFilter: '',
    categoryFilter: '',
    sortField: 'name',
    sortOrder: 'asc',
    viewMode: 'grid', // 'grid' or 'list'
    currentView: 'browse', // 'browse', 'duplicates', 'stats'
    stats: null,
    extensions: [],
    categories: [],
    duplicates: null
};

// ============================================
// API Functions
// ============================================
async function fetchStats() {
    const response = await fetch('/api/stats');
    return await response.json();
}

async function fetchAssets() {
    const params = new URLSearchParams({
        q: state.searchQuery,
        ext: state.extensionFilter,
        cat: state.categoryFilter,
        page: state.currentPage,
        per_page: state.perPage,
        sort: state.sortField,
        order: state.sortOrder
    });
    
    const response = await fetch(`/api/assets?${params}`);
    return await response.json();
}

async function fetchAssetDetail(assetId) {
    const response = await fetch(`/api/asset/${assetId}`);
    return await response.json();
}

async function fetchDuplicates() {
    const response = await fetch('/api/duplicates');
    return await response.json();
}

async function fetchCategories() {
    const response = await fetch('/api/categories');
    return await response.json();
}

async function fetchExtensions() {
    const response = await fetch('/api/extensions');
    return await response.json();
}

async function reloadCatalog() {
    const response = await fetch('/api/reload', { method: 'POST' });
    return await response.json();
}

// ============================================
// Utility Functions
// ============================================
function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
}

function formatDate(isoString) {
    const date = new Date(isoString);
    return date.toLocaleDateString('en-US', { 
        year: 'numeric', 
        month: 'short', 
        day: 'numeric' 
    });
}

function getExtClass(ext) {
    const extName = ext.replace('.', '').toLowerCase();
    const mapping = {
        'blend': 'ext-blend',
        'fbx': 'ext-fbx',
        'obj': 'ext-obj',
        'gltf': 'ext-gltf',
        'glb': 'ext-gltf',
        'stl': 'ext-stl',
        'max': 'ext-max',
        '3ds': 'ext-max',
        'c4d': 'ext-c4d',
        'skp': 'ext-skp'
    };
    return mapping[extName] || 'ext-blend';
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// ============================================
// Render Functions
// ============================================
function renderExtensionFilters() {
    const container = document.getElementById('extension-filters');
    if (!state.stats?.by_extension) {
        container.innerHTML = '<div class="loading"><div class="spinner"></div></div>';
        return;
    }
    
    const sorted = Object.entries(state.stats.by_extension)
        .sort((a, b) => b[1] - a[1]);
    
    container.innerHTML = sorted.map(([ext, count]) => `
        <div class="filter-item ${state.extensionFilter === ext ? 'active' : ''}" data-ext="${ext}">
            <span class="ext-badge ${getExtClass(ext)}">${ext}</span>
            <span class="count">${count}</span>
        </div>
    `).join('');
    
    // Add click handlers
    container.querySelectorAll('.filter-item').forEach(item => {
        item.addEventListener('click', () => {
            const ext = item.dataset.ext;
            state.extensionFilter = state.extensionFilter === ext ? '' : ext;
            state.currentPage = 1;
            loadAssets();
            renderExtensionFilters();
        });
    });
}

function renderCategoryFilters() {
    const container = document.getElementById('category-filters');
    if (!state.stats?.by_category) {
        container.innerHTML = '';
        return;
    }
    
    const sorted = Object.entries(state.stats.by_category)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 20);
    
    container.innerHTML = sorted.map(([cat, count]) => `
        <div class="filter-item ${state.categoryFilter === cat ? 'active' : ''}" data-cat="${cat}">
            <span>${cat}</span>
            <span class="count">${count}</span>
        </div>
    `).join('');
    
    // Add click handlers
    container.querySelectorAll('.filter-item').forEach(item => {
        item.addEventListener('click', () => {
            const cat = item.dataset.cat;
            state.categoryFilter = state.categoryFilter === cat ? '' : cat;
            state.currentPage = 1;
            loadAssets();
            renderCategoryFilters();
        });
    });
}

function renderAssets() {
    const container = document.getElementById('assets-grid');
    
    if (state.assets.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 2L2 7l10 5 10-5-10-5z"/>
                    <path d="M2 17l10 5 10-5"/>
                    <path d="M2 12l10 5 10-5"/>
                </svg>
                <p>No assets found</p>
            </div>
        `;
        return;
    }
    
    container.className = `assets-grid ${state.viewMode === 'list' ? 'list-view' : ''}`;
    
    container.innerHTML = state.assets.map(asset => `
        <div class="asset-card" data-id="${asset.id}">
            <div class="asset-thumbnail">
                <span class="ext-icon ${getExtClass(asset.extension)}">${asset.extension.replace('.', '')}</span>
                ${asset.archive_path ? '<span class="archived-badge">ZIP</span>' : ''}
            </div>
            <div class="asset-info">
                <div class="asset-name" title="${asset.filename}">${asset.filename}</div>
                <div class="asset-meta">
                    <span class="asset-size">${formatBytes(asset.size_bytes)}</span>
                    <span class="asset-path" title="${asset.categories.join(' / ')}">${asset.categories.join(' / ') || 'Root'}</span>
                </div>
            </div>
        </div>
    `).join('');
    
    // Add click handlers
    container.querySelectorAll('.asset-card').forEach(card => {
        card.addEventListener('click', () => showAssetDetail(card.dataset.id));
    });
}

function renderPagination() {
    const container = document.getElementById('pagination');
    
    if (state.totalPages <= 1) {
        container.innerHTML = '';
        return;
    }
    
    let pages = [];
    const maxVisible = 5;
    let start = Math.max(1, state.currentPage - Math.floor(maxVisible / 2));
    let end = Math.min(state.totalPages, start + maxVisible - 1);
    
    if (end - start < maxVisible - 1) {
        start = Math.max(1, end - maxVisible + 1);
    }
    
    // Previous button
    pages.push(`<button class="page-btn" ${state.currentPage === 1 ? 'disabled' : ''} data-page="${state.currentPage - 1}">← Prev</button>`);
    
    // First page
    if (start > 1) {
        pages.push(`<button class="page-btn" data-page="1">1</button>`);
        if (start > 2) pages.push('<span class="page-info">...</span>');
    }
    
    // Page numbers
    for (let i = start; i <= end; i++) {
        pages.push(`<button class="page-btn ${i === state.currentPage ? 'active' : ''}" data-page="${i}">${i}</button>`);
    }
    
    // Last page
    if (end < state.totalPages) {
        if (end < state.totalPages - 1) pages.push('<span class="page-info">...</span>');
        pages.push(`<button class="page-btn" data-page="${state.totalPages}">${state.totalPages}</button>`);
    }
    
    // Next button
    pages.push(`<button class="page-btn" ${state.currentPage === state.totalPages ? 'disabled' : ''} data-page="${state.currentPage + 1}">Next →</button>`);
    
    container.innerHTML = pages.join('');
    
    // Add click handlers
    container.querySelectorAll('.page-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            if (!btn.disabled) {
                state.currentPage = parseInt(btn.dataset.page);
                loadAssets();
            }
        });
    });
}

function renderResultsCount() {
    const el = document.getElementById('results-count');
    el.textContent = `${state.totalAssets.toLocaleString()} assets`;
    
    const filtersEl = document.getElementById('active-filters');
    const filters = [];
    if (state.searchQuery) filters.push(`"${state.searchQuery}"`);
    if (state.extensionFilter) filters.push(state.extensionFilter);
    if (state.categoryFilter) filters.push(state.categoryFilter);
    filtersEl.textContent = filters.length ? `• Filtered: ${filters.join(', ')}` : '';
}

function renderDuplicates() {
    const container = document.getElementById('duplicates-list');
    
    if (!state.duplicates || state.duplicates.duplicates.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M22 11.08V12a10 10 0 11-5.93-9.14"/>
                    <polyline points="22 4 12 14.01 9 11.01"/>
                </svg>
                <p>No duplicates found! 🎉</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = state.duplicates.duplicates.map(group => `
        <div class="duplicate-group">
            <div class="duplicate-header">
                <h4>${group.count} copies</h4>
                <span class="stats">Wasting ${formatBytes(group.total_size - (group.total_size / group.count))}</span>
            </div>
            <div class="duplicate-items">
                ${group.assets.map(asset => `
                    <div class="duplicate-item" data-id="${asset.id}">
                        <span class="ext-badge ${getExtClass(asset.extension)}">${asset.extension}</span>
                        <span class="path">${asset.path}</span>
                        <span class="size">${formatBytes(asset.size_bytes)}</span>
                    </div>
                `).join('')}
            </div>
        </div>
    `).join('');
    
    // Add click handlers
    container.querySelectorAll('.duplicate-item').forEach(item => {
        item.addEventListener('click', () => showAssetDetail(item.dataset.id));
    });
}

function renderStats() {
    const container = document.getElementById('stats-content');
    
    if (!state.stats) {
        container.innerHTML = '<div class="loading"><div class="spinner"></div></div>';
        return;
    }
    
    const byExt = Object.entries(state.stats.by_extension || {}).sort((a, b) => b[1] - a[1]);
    const maxCount = byExt.length > 0 ? byExt[0][1] : 1;
    
    container.innerHTML = `
        <div class="stat-card">
            <h3>Total Assets</h3>
            <div class="stat-value">${state.stats.total_assets?.toLocaleString() || 0}</div>
        </div>
        
        <div class="stat-card">
            <h3>Duplicate Groups</h3>
            <div class="stat-value">${state.stats.duplicates || 0}</div>
        </div>
        
        <div class="stat-card">
            <h3>Categories</h3>
            <div class="stat-value">${Object.keys(state.stats.by_category || {}).length}</div>
        </div>
        
        <div class="stat-card">
            <h3>File Types</h3>
            <div class="stat-value">${Object.keys(state.stats.by_extension || {}).length}</div>
        </div>
        
        <div class="stat-card" style="grid-column: span 2;">
            <h3>Assets by Type</h3>
            <div class="stat-chart">
                ${byExt.slice(0, 10).map(([ext, count]) => `
                    <div class="chart-bar">
                        <span class="label">${ext}</span>
                        <div class="bar">
                            <div class="fill ${getExtClass(ext)}" style="width: ${(count / maxCount) * 100}%"></div>
                        </div>
                        <span class="count">${count}</span>
                    </div>
                `).join('')}
            </div>
        </div>
        
        <div class="stat-card" style="grid-column: span 2;">
            <h3>Source Path</h3>
            <div style="font-family: var(--font-mono); color: var(--text-secondary); word-break: break-all;">
                ${state.stats.source_path || 'Not set'}
            </div>
            <div style="margin-top: 16px; font-size: 0.85rem; color: var(--text-muted);">
                Last updated: ${state.stats.updated_at ? formatDate(state.stats.updated_at) : 'Never'}
            </div>
        </div>
    `;
}

async function showAssetDetail(assetId) {
    const panel = document.getElementById('detail-panel');
    const content = document.getElementById('detail-content');
    
    panel.classList.add('open');
    content.innerHTML = '<div class="loading"><div class="spinner"></div></div>';
    
    try {
        const asset = await fetchAssetDetail(assetId);
        const meta = asset.blender_metadata;
        
        content.innerHTML = `
            <div class="detail-thumbnail">
                <span class="ext-icon ${getExtClass(asset.extension)}">${asset.extension.replace('.', '')}</span>
            </div>
            
            <h2 class="detail-name">${asset.filename}</h2>
            <p class="detail-path">${asset.path}</p>
            
            <div class="detail-section">
                <h4>File Information</h4>
                <div class="detail-grid">
                    <div class="detail-item">
                        <div class="label">Size</div>
                        <div class="value">${formatBytes(asset.size_bytes)}</div>
                    </div>
                    <div class="detail-item">
                        <div class="label">Modified</div>
                        <div class="value">${formatDate(asset.modified_time)}</div>
                    </div>
                    <div class="detail-item">
                        <div class="label">Type</div>
                        <div class="value">${asset.extension}</div>
                    </div>
                    <div class="detail-item">
                        <div class="label">Hash</div>
                        <div class="value" style="font-size: 0.7rem;">${asset.file_hash?.slice(0, 12) || 'N/A'}...</div>
                    </div>
                </div>
            </div>
            
            ${asset.categories.length > 0 ? `
                <div class="detail-section">
                    <h4>Categories</h4>
                    <div class="detail-tags">
                        ${asset.categories.map(cat => `<span class="detail-tag">${cat}</span>`).join('')}
                    </div>
                </div>
            ` : ''}
            
            ${asset.archive_path ? `
                <div class="detail-section">
                    <h4>Archive Location</h4>
                    <div class="detail-metadata">
                        <div class="metadata-row">
                            <span class="key">Archive</span>
                            <span class="val" style="font-size: 0.75rem; word-break: break-all;">${asset.archive_path}</span>
                        </div>
                        <div class="metadata-row">
                            <span class="key">Member</span>
                            <span class="val" style="font-size: 0.75rem; word-break: break-all;">${asset.archive_member}</span>
                        </div>
                    </div>
                </div>
            ` : ''}
            
            ${meta && meta.success !== false ? `
                <!-- Geometry Summary -->
                <div class="detail-section">
                    <h4>🔷 Geometry</h4>
                    <div class="detail-grid">
                        <div class="detail-item">
                            <div class="label">Vertices</div>
                            <div class="value">${(meta.summary?.total_vertices || 0).toLocaleString()}</div>
                        </div>
                        <div class="detail-item">
                            <div class="label">Faces</div>
                            <div class="value">${(meta.summary?.total_faces || 0).toLocaleString()}</div>
                        </div>
                        <div class="detail-item">
                            <div class="label">Edges</div>
                            <div class="value">${(meta.summary?.total_edges || 0).toLocaleString()}</div>
                        </div>
                        <div class="detail-item">
                            <div class="label">Meshes</div>
                            <div class="value">${meta.summary?.mesh_count || 0}</div>
                        </div>
                    </div>
                </div>
                
                <!-- Bounding Box / Dimensions -->
                ${meta.bounding_box ? `
                    <div class="detail-section">
                        <h4>📐 Dimensions</h4>
                        <div class="detail-metadata">
                            <div class="metadata-row">
                                <span class="key">Size (X×Y×Z)</span>
                                <span class="val">${meta.bounding_box.dimensions[0].toFixed(2)} × ${meta.bounding_box.dimensions[1].toFixed(2)} × ${meta.bounding_box.dimensions[2].toFixed(2)} m</span>
                            </div>
                            <div class="metadata-row">
                                <span class="key">Center</span>
                                <span class="val">(${meta.bounding_box.center[0].toFixed(2)}, ${meta.bounding_box.center[1].toFixed(2)}, ${meta.bounding_box.center[2].toFixed(2)})</span>
                            </div>
                            <div class="metadata-row">
                                <span class="key">Min Bound</span>
                                <span class="val">(${meta.bounding_box.min[0].toFixed(2)}, ${meta.bounding_box.min[1].toFixed(2)}, ${meta.bounding_box.min[2].toFixed(2)})</span>
                            </div>
                            <div class="metadata-row">
                                <span class="key">Max Bound</span>
                                <span class="val">(${meta.bounding_box.max[0].toFixed(2)}, ${meta.bounding_box.max[1].toFixed(2)}, ${meta.bounding_box.max[2].toFixed(2)})</span>
                            </div>
                        </div>
                    </div>
                ` : ''}
                
                <!-- Objects with Transforms -->
                ${meta.objects && meta.objects.length > 0 ? `
                    <div class="detail-section">
                        <h4>🎯 Objects (${meta.objects.length})</h4>
                        <div class="objects-list">
                            ${meta.objects.slice(0, 10).map(obj => `
                                <div class="object-item">
                                    <div class="object-header">
                                        <span class="object-type">${obj.type}</span>
                                        <span class="object-name">${obj.name}</span>
                                    </div>
                                    <div class="object-transforms">
                                        <div class="transform-row">
                                            <span class="transform-label">Position:</span>
                                            <span class="transform-value">(${obj.location?.map(v => v.toFixed(2)).join(', ') || '0, 0, 0'})</span>
                                        </div>
                                        <div class="transform-row">
                                            <span class="transform-label">Rotation:</span>
                                            <span class="transform-value">(${obj.rotation_euler?.map(v => v.toFixed(1)).join('°, ') || '0, 0, 0'}°)</span>
                                        </div>
                                        <div class="transform-row">
                                            <span class="transform-label">Scale:</span>
                                            <span class="transform-value">(${obj.scale?.map(v => v.toFixed(2)).join(', ') || '1, 1, 1'})</span>
                                        </div>
                                        ${obj.mesh ? `
                                            <div class="transform-row">
                                                <span class="transform-label">Mesh:</span>
                                                <span class="transform-value">${obj.mesh.vertices} verts, ${obj.mesh.polygons} faces</span>
                                            </div>
                                        ` : ''}
                                        ${obj.armature ? `
                                            <div class="transform-row">
                                                <span class="transform-label">Bones:</span>
                                                <span class="transform-value">${obj.armature.bone_count || obj.armature.bones?.length || 0}</span>
                                            </div>
                                        ` : ''}
                                    </div>
                                </div>
                            `).join('')}
                            ${meta.objects.length > 10 ? `<div class="more-indicator">... and ${meta.objects.length - 10} more objects</div>` : ''}
                        </div>
                    </div>
                ` : ''}
                
                <!-- Materials -->
                ${meta.materials && meta.materials.length > 0 ? `
                    <div class="detail-section">
                        <h4>🎨 Materials (${meta.materials.length})</h4>
                        <div class="detail-tags">
                            ${meta.materials.map(mat => `<span class="detail-tag material-tag">${mat.name}</span>`).join('')}
                        </div>
                    </div>
                ` : ''}
                
                <!-- Textures -->
                ${meta.textures && meta.textures.length > 0 ? `
                    <div class="detail-section">
                        <h4>🖼️ Textures (${meta.textures.length})</h4>
                        <div class="detail-metadata">
                            ${meta.textures.slice(0, 5).map(tex => `
                                <div class="metadata-row">
                                    <span class="key">${tex.name}</span>
                                    <span class="val">${tex.size ? tex.size[0] + '×' + tex.size[1] : 'N/A'}</span>
                                </div>
                            `).join('')}
                            ${meta.textures.length > 5 ? `<div class="more-indicator">... and ${meta.textures.length - 5} more</div>` : ''}
                        </div>
                    </div>
                ` : ''}
                
                <!-- Animations -->
                ${meta.animations && meta.animations.length > 0 ? `
                    <div class="detail-section">
                        <h4>🎬 Animations (${meta.animations.length})</h4>
                        <div class="detail-metadata">
                            ${meta.animations.map(anim => `
                                <div class="metadata-row">
                                    <span class="key">${anim.name}</span>
                                    <span class="val">${anim.frame_end - anim.frame_start} frames</span>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                ` : ''}
                
                <!-- Armatures -->
                ${meta.summary?.armature_count > 0 ? `
                    <div class="detail-section">
                        <h4>🦴 Rigging</h4>
                        <div class="detail-grid">
                            <div class="detail-item">
                                <div class="label">Armatures</div>
                                <div class="value">${meta.summary.armature_count}</div>
                            </div>
                            <div class="detail-item">
                                <div class="label">Bones</div>
                                <div class="value">${meta.objects.filter(o => o.type === 'ARMATURE').reduce((sum, o) => sum + (o.armature?.bones?.length || 0), 0)}</div>
                            </div>
                        </div>
                    </div>
                ` : ''}
                
                <!-- Blender Version -->
                ${meta.blender_version ? `
                    <div class="detail-section">
                        <h4>ℹ️ Extracted With</h4>
                        <div class="detail-metadata">
                            <div class="metadata-row">
                                <span class="key">Blender</span>
                                <span class="val">v${meta.blender_version}</span>
                            </div>
                        </div>
                    </div>
                ` : ''}
            ` : `
                <div class="detail-section">
                    <h4>3D Metadata</h4>
                    <p class="no-metadata">No Blender metadata extracted yet. Run indexer with --blender-metadata flag.</p>
                </div>
            `}
        `;
    } catch (error) {
        content.innerHTML = `<div class="empty-state"><p>Error loading asset details</p></div>`;
    }
}

function closeDetailPanel() {
    document.getElementById('detail-panel').classList.remove('open');
}

// ============================================
// Data Loading
// ============================================
async function loadAssets() {
    const container = document.getElementById('assets-grid');
    container.innerHTML = '<div class="loading"><div class="spinner"></div><p>Loading assets...</p></div>';
    
    try {
        const data = await fetchAssets();
        state.assets = data.assets;
        state.totalAssets = data.total;
        state.totalPages = data.total_pages;
        
        renderAssets();
        renderPagination();
        renderResultsCount();
    } catch (error) {
        container.innerHTML = '<div class="empty-state"><p>Error loading assets. Is the catalog indexed?</p></div>';
    }
}

async function loadStats() {
    try {
        state.stats = await fetchStats();
        renderExtensionFilters();
        renderCategoryFilters();
        renderStats();
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

async function loadDuplicates() {
    const container = document.getElementById('duplicates-list');
    container.innerHTML = '<div class="loading"><div class="spinner"></div><p>Finding duplicates...</p></div>';
    
    try {
        state.duplicates = await fetchDuplicates();
        renderDuplicates();
    } catch (error) {
        container.innerHTML = '<div class="empty-state"><p>Error loading duplicates</p></div>';
    }
}

// ============================================
// Event Handlers
// ============================================
function setupEventListeners() {
    // Search
    const searchInput = document.getElementById('search-input');
    searchInput.addEventListener('input', debounce(() => {
        state.searchQuery = searchInput.value;
        state.currentPage = 1;
        loadAssets();
    }, 300));
    
    // Keyboard shortcut for search
    document.addEventListener('keydown', (e) => {
        if (e.key === '/' && document.activeElement !== searchInput) {
            e.preventDefault();
            searchInput.focus();
        }
        if (e.key === 'Escape') {
            closeDetailPanel();
            searchInput.blur();
        }
    });
    
    // Sort
    const sortSelect = document.getElementById('sort-select');
    sortSelect.addEventListener('change', () => {
        const [field, order] = sortSelect.value.split('-');
        state.sortField = field;
        state.sortOrder = order;
        state.currentPage = 1;
        loadAssets();
    });
    
    // View toggle
    document.getElementById('view-grid').addEventListener('click', () => {
        state.viewMode = 'grid';
        document.getElementById('view-grid').classList.add('active');
        document.getElementById('view-list').classList.remove('active');
        renderAssets();
    });
    
    document.getElementById('view-list').addEventListener('click', () => {
        state.viewMode = 'list';
        document.getElementById('view-list').classList.add('active');
        document.getElementById('view-grid').classList.remove('active');
        renderAssets();
    });
    
    // Navigation
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            const view = item.dataset.view;
            
            // Update nav
            document.querySelectorAll('.nav-item').forEach(i => i.classList.remove('active'));
            item.classList.add('active');
            
            // Update views
            document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
            document.getElementById(`${view}-view`).classList.add('active');
            
            state.currentView = view;
            
            // Load view-specific data
            if (view === 'duplicates' && !state.duplicates) {
                loadDuplicates();
            }
            if (view === 'stats') {
                renderStats();
            }
        });
    });
    
    // Reload button
    document.getElementById('reload-btn').addEventListener('click', async () => {
        const btn = document.getElementById('reload-btn');
        btn.disabled = true;
        btn.innerHTML = '<div class="spinner" style="width: 16px; height: 16px;"></div> Reloading...';
        
        try {
            await reloadCatalog();
            await loadStats();
            await loadAssets();
            state.duplicates = null;
        } catch (error) {
            console.error('Error reloading:', error);
        }
        
        btn.disabled = false;
        btn.innerHTML = `
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M21 12a9 9 0 11-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/>
                <path d="M21 3v5h-5"/>
            </svg>
            Reload Catalog
        `;
    });
    
    // Close detail panel
    document.getElementById('close-detail').addEventListener('click', closeDetailPanel);
    
    // Click outside detail panel to close
    document.querySelector('.main').addEventListener('click', (e) => {
        if (!e.target.closest('.asset-card') && !e.target.closest('.duplicate-item')) {
            closeDetailPanel();
        }
    });
}

// ============================================
// Initialize
// ============================================
async function init() {
    setupEventListeners();
    await loadStats();
    await loadAssets();
}

// Start the app
document.addEventListener('DOMContentLoaded', init);

