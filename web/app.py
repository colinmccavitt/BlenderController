"""
Flask web application for browsing the asset catalog
"""
import os
from pathlib import Path
from flask import Flask, render_template, jsonify, request, send_from_directory
from flask_cors import CORS

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import WEB_HOST, WEB_PORT, DATA_DIR, THUMBNAILS_DIR
from indexer.catalog import AssetCatalog

app = Flask(__name__, 
            template_folder='templates',
            static_folder='static')
CORS(app)

# Load catalog
catalog = AssetCatalog()


def reload_catalog():
    """Reload catalog from disk"""
    global catalog
    catalog = AssetCatalog()
    catalog.load()


@app.before_request
def before_request():
    """Reload catalog on each request (for development)"""
    # In production, you'd want to cache this
    if not catalog.assets:
        catalog.load()


@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')


@app.route('/api/stats')
def api_stats():
    """Get catalog statistics"""
    return jsonify(catalog.get_statistics())


@app.route('/api/assets')
def api_assets():
    """
    Get assets with search and filtering.
    
    Query params:
        q: Search query
        ext: Filter by extension
        cat: Filter by category
        page: Page number (1-indexed)
        per_page: Items per page
        sort: Sort field (name, size, date)
        order: Sort order (asc, desc)
    """
    query = request.args.get('q', '')
    ext_filter = request.args.get('ext', '')
    cat_filter = request.args.get('cat', '')
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 50))
    sort_field = request.args.get('sort', 'name')
    sort_order = request.args.get('order', 'asc')
    
    # Build filters
    filters = {}
    if ext_filter:
        filters['extension'] = ext_filter if ext_filter.startswith('.') else f'.{ext_filter}'
    if cat_filter:
        filters['category'] = cat_filter
    
    # Search
    results = catalog.search(query, filters if filters else None)
    
    # Sort
    reverse = sort_order == 'desc'
    if sort_field == 'name':
        results.sort(key=lambda x: x.filename.lower(), reverse=reverse)
    elif sort_field == 'size':
        results.sort(key=lambda x: x.size_bytes, reverse=reverse)
    elif sort_field == 'date':
        results.sort(key=lambda x: x.modified_time, reverse=reverse)
    elif sort_field == 'ext':
        results.sort(key=lambda x: x.extension, reverse=reverse)
    
    # Paginate
    total = len(results)
    start = (page - 1) * per_page
    end = start + per_page
    paginated = results[start:end]
    
    return jsonify({
        'total': total,
        'page': page,
        'per_page': per_page,
        'total_pages': (total + per_page - 1) // per_page,
        'assets': [a.to_dict() for a in paginated]
    })


@app.route('/api/asset/<asset_id>')
def api_asset_detail(asset_id):
    """Get detailed info for a single asset"""
    asset = catalog.get_asset(asset_id)
    if asset:
        return jsonify(asset.to_dict())
    return jsonify({'error': 'Asset not found'}), 404


@app.route('/api/duplicates')
def api_duplicates():
    """Get all duplicate groups"""
    duplicates = catalog.find_duplicates()
    
    result = []
    for file_hash, assets in duplicates.items():
        result.append({
            'hash': file_hash,
            'count': len(assets),
            'total_size': sum(a.size_bytes for a in assets),
            'assets': [a.to_dict() for a in assets]
        })
    
    # Sort by count descending
    result.sort(key=lambda x: x['count'], reverse=True)
    
    return jsonify({
        'total_groups': len(result),
        'duplicates': result
    })


@app.route('/api/categories')
def api_categories():
    """Get all categories"""
    return jsonify(catalog.get_all_categories())


@app.route('/api/extensions')
def api_extensions():
    """Get all extensions"""
    return jsonify(catalog.get_all_extensions())


@app.route('/api/reload', methods=['POST'])
def api_reload():
    """Reload catalog from disk"""
    reload_catalog()
    return jsonify({'success': True, 'total_assets': len(catalog.assets)})


@app.route('/thumbnail/<asset_id>')
def get_thumbnail(asset_id):
    """Serve asset thumbnail"""
    thumbnail_path = THUMBNAILS_DIR / f"{asset_id}.png"
    if thumbnail_path.exists():
        return send_from_directory(THUMBNAILS_DIR, f"{asset_id}.png")
    # Return placeholder
    return send_from_directory(app.static_folder, 'placeholder.svg')


def run_server(host=WEB_HOST, port=WEB_PORT, debug=True):
    """Run the Flask development server"""
    print(f"Starting web server at http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    run_server()



