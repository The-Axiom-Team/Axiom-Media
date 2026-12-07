#app.py
import os
import sys
import json
import re
import sqlite3
import threading
from datetime import datetime
from flask import Flask, render_template, jsonify, request, send_from_directory
from PIL import Image
from jinja2 import ChoiceLoader, FileSystemLoader
import io
import base64
import shutil

if sys.platform == 'win32':
    import io as io_module
    sys.stdout = io_module.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stdout.reconfigure(line_buffering=True)

app = Flask(__name__)

# ============== مسیرها ==============
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_DATA_DIR = os.path.join(BASE_DIR, 'Engine', 'data')

# ---- Local ----
VIDEOS_DIR = os.path.join(ENGINE_DATA_DIR, 'videos')
THUMBNAILS_DIR = os.path.join(ENGINE_DATA_DIR, 'thumbnails')
DB_PATH = os.path.join(ENGINE_DATA_DIR, 'data.db')

# ---- Local Pictures ----
USER_DIR = os.path.join(BASE_DIR, 'Engine', 'User')
PICTURES_DIR = os.path.join(USER_DIR, 'Pictures')
PICTURES_THUMBNAILS_DIR = os.path.join(ENGINE_DATA_DIR, 'pictures_thumbnails')
PICTURES_DB_PATH = os.path.join(ENGINE_DATA_DIR, 'pictures.db')

# ---- Genesys Server (External) ----
GENESYS_ROOT = r"F:\Axiom Media"
GENESYS_VIDEOS_DIR = os.path.join(GENESYS_ROOT, 'Engine', 'data', 'test')
GENESYS_THUMBNAILS_DIR = os.path.join(GENESYS_ROOT, 'Engine', 'data', 'test', 'thumbnails')
GENESYS_PICTURES_DIR = os.path.join(GENESYS_ROOT, 'Engine', 'User', 'Pictures')
GENESYS_PICTURES_THUMBNAILS_DIR = os.path.join(GENESYS_ROOT, 'Engine', 'data', 'pictures_thumbnails')
GENESYS_AVAILABLE = os.path.exists(GENESYS_ROOT)

GENESYS_DATABASE_JSON = os.path.join(GENESYS_VIDEOS_DIR, 'database.json')


# ---- User Preferences ----
FAVORITES_FILE = os.path.join(USER_DIR, 'favorites.json')
WATCH_LATER_FILE = os.path.join(USER_DIR, 'watch_later.json')


def load_user_list(filepath):
    if not os.path.exists(filepath):
        return set()
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return set(data) if isinstance(data, list) else set()
    except:
        return set()

def save_user_list(filepath, items_set):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(sorted(list(items_set)), f, ensure_ascii=False, indent=2)

def toggle_user_item(filepath, video_id):
    items = load_user_list(filepath)
    video_id = int(video_id)
    if video_id in items:
        items.remove(video_id)
        added = False
    else:
        items.add(video_id)
        added = True
    save_user_list(filepath, items)
    return added

@app.route('/api/user/preferences')
def user_preferences():
    return jsonify({
        'favorites': list(load_user_list(FAVORITES_FILE)),
        'watch_later': list(load_user_list(WATCH_LATER_FILE))
    })

@app.route('/api/user/favorites/toggle', methods=['POST'])
def toggle_favorite():
    data = request.json or {}
    video_id = data.get('video_id')
    if not video_id:
        return jsonify({'status': 'error', 'message': 'video_id required'}), 400
    added = toggle_user_item(FAVORITES_FILE, video_id)
    return jsonify({'status': 'ok', 'added': added})

@app.route('/api/user/watch_later/toggle', methods=['POST'])
def toggle_watch_later():
    data = request.json or {}
    video_id = data.get('video_id')
    if not video_id:
        return jsonify({'status': 'error', 'message': 'video_id required'}), 400
    added = toggle_user_item(WATCH_LATER_FILE, video_id)
    return jsonify({'status': 'ok', 'added': added})


# ---- Launcher ----
LAUNCHER_DIR = os.path.dirname(os.path.dirname(os.path.dirname(BASE_DIR)))
LAUNCHER_STATIC = os.path.join(LAUNCHER_DIR, 'static')

# ⭐⭐⭐ Shared Templates ⭐⭐⭐
LOCAL_TEMPLATES = os.path.join(BASE_DIR, 'templates')
SHARED_TEMPLATES = os.path.join(LAUNCHER_STATIC, 'projects', 'components')

app.jinja_loader = ChoiceLoader([
    FileSystemLoader(LOCAL_TEMPLATES),
    FileSystemLoader(SHARED_TEMPLATES),
])

# ============== Log to File ==============
class TeeLogger:
    def __init__(self, filename, original_stream):
        self.terminal = original_stream
        self.log = open(filename, 'w', encoding='utf-8')

    def write(self, message):
        self.terminal.write(message)
        self.log.write(message)
        self.log.flush()

    def flush(self):
        self.terminal.flush()
        self.log.flush()

LOG_FILE = os.path.join(BASE_DIR, 'log.txt')
sys.stdout = TeeLogger(LOG_FILE, sys.stdout)
sys.stderr = TeeLogger(LOG_FILE, sys.stderr)

print(f"📝 Log file: {LOG_FILE}")

# ---- ایجاد پوشه‌های محلی ----
os.makedirs(VIDEOS_DIR, exist_ok=True)
os.makedirs(THUMBNAILS_DIR, exist_ok=True)
os.makedirs(PICTURES_DIR, exist_ok=True)
os.makedirs(PICTURES_THUMBNAILS_DIR, exist_ok=True)

if GENESYS_AVAILABLE:
    os.makedirs(GENESYS_VIDEOS_DIR, exist_ok=True)
    os.makedirs(GENESYS_THUMBNAILS_DIR, exist_ok=True)
    os.makedirs(GENESYS_PICTURES_DIR, exist_ok=True)
    os.makedirs(GENESYS_PICTURES_THUMBNAILS_DIR, exist_ok=True)
    print(f"✅ Genesys Server available: {GENESYS_ROOT}")
else:
    print(f"⚠️ Genesys Server not available: {GENESYS_ROOT}")

print(f"📁 BASE_DIR: {BASE_DIR}")
print(f"📁 VIDEOS_DIR: {VIDEOS_DIR}")
print(f"📁 GENESYS_VIDEOS_DIR: {GENESYS_VIDEOS_DIR}")
print(f"📁 PICTURES_DIR: {PICTURES_DIR}")
print(f"📁 LAUNCHER_DIR: {LAUNCHER_DIR}")

THUMBNAIL_MAX_WIDTH = 426
THUMBNAIL_MAX_HEIGHT = 240


# ============== Launcher Component Routes ==============
@app.route('/rain-on')
def rain_on():
    return send_from_directory(LAUNCHER_STATIC, 'js/rain-drop.js')


@app.route('/launcher-root-css')
def launcher_root_css():
    try:
        return send_from_directory(LAUNCHER_STATIC, 'css/root.css')
    except:
        return '', 404


@app.route('/launcher-project-styles')
def launcher_projects_styles():
    return send_from_directory(LAUNCHER_STATIC, 'projects/styles.css')


@app.route('/launcher-Axiom-SVG')
def launcher_Axiom_SVG():
    return send_from_directory(LAUNCHER_STATIC, 'js/Axiom-SVG.js')


@app.route('/launcher-project-rain-component')
def launcher_project_rain_component():
    return send_from_directory(LAUNCHER_STATIC, 'projects/components/rain.html')


@app.route('/launcher-project-css-rooter')
def launcher_project_css_rooter():
    return send_from_directory(LAUNCHER_STATIC, 'projects/components/rooter.html')


@app.route('/color-sync')
def color_sync():
    return send_from_directory(LAUNCHER_STATIC, 'js/color-sync.js')


@app.route('/launcher-project-color-component')
def launcher_project_color_component():
    return send_from_directory(LAUNCHER_STATIC, 'projects/components/colors.html')


# ============== Video Database ==============
def get_video_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_video_db():
    conn = get_video_db()
    cursor = conn.cursor()

    for col_def in [
        'source TEXT DEFAULT "local"',
        'language TEXT DEFAULT "english"',
        'star TEXT DEFAULT ""',
        'subcategory TEXT DEFAULT ""',
        'age_group TEXT DEFAULT ""',
        'category_type TEXT DEFAULT ""',
        'category_subtype TEXT DEFAULT ""',
        'category_sub_subtype TEXT DEFAULT ""',
        'video_width INTEGER DEFAULT 0',
        'video_height INTEGER DEFAULT 0',
        'channel TEXT DEFAULT ""',
        'thumbnail_failed INTEGER DEFAULT 0',
        'region TEXT DEFAULT "usa"',  # ⭐ Region
    ]:
        try:
            cursor.execute(f'ALTER TABLE videos ADD COLUMN {col_def}')
        except:
            pass

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            folder TEXT DEFAULT '',
            full_path TEXT NOT NULL UNIQUE,
            genre TEXT DEFAULT '',
            actor TEXT DEFAULT '',
            title TEXT DEFAULT '',
            category TEXT DEFAULT 'Uncategorized',
            star TEXT DEFAULT '',
            subcategory TEXT DEFAULT '',
            age_group TEXT DEFAULT '',
            category_type TEXT DEFAULT '',
            category_subtype TEXT DEFAULT '',
            category_sub_subtype TEXT DEFAULT '',
            channel TEXT DEFAULT '',
            language TEXT DEFAULT 'english',
            region TEXT DEFAULT 'usa',
            source TEXT DEFAULT 'local',
            size INTEGER DEFAULT 0,
            size_str TEXT DEFAULT '',
            thumbnail_path TEXT DEFAULT '',
            has_thumbnail INTEGER DEFAULT 0,
            video_width INTEGER DEFAULT 0,
            video_height INTEGER DEFAULT 0,
            file_modified REAL DEFAULT 0,
            thumbnail_failed INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS video_tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id INTEGER,
            tag TEXT,
            FOREIGN KEY (video_id) REFERENCES videos (id) ON DELETE CASCADE,
            UNIQUE(video_id, tag)
        )
    ''')

    for idx in [
        'CREATE INDEX IF NOT EXISTS idx_videos_source ON videos(source)',
        'CREATE INDEX IF NOT EXISTS idx_videos_language ON videos(language)',
        'CREATE INDEX IF NOT EXISTS idx_videos_channel ON videos(channel)',
        'CREATE INDEX IF NOT EXISTS idx_videos_subcategory ON videos(subcategory)',
        'CREATE INDEX IF NOT EXISTS idx_videos_star ON videos(star)',
        'CREATE INDEX IF NOT EXISTS idx_videos_actor ON videos(actor)',
        'CREATE INDEX IF NOT EXISTS idx_videos_age_group ON videos(age_group)',
        'CREATE INDEX IF NOT EXISTS idx_videos_category_type ON videos(category_type)',
        'CREATE INDEX IF NOT EXISTS idx_videos_category_subtype ON videos(category_subtype)',
        'CREATE INDEX IF NOT EXISTS idx_videos_category_sub_subtype ON videos(category_sub_subtype)',
        'CREATE INDEX IF NOT EXISTS idx_videos_has_thumbnail ON videos(has_thumbnail)',
        'CREATE INDEX IF NOT EXISTS idx_videos_full_path ON videos(full_path)',
        'CREATE INDEX IF NOT EXISTS idx_video_tags_tag ON video_tags(tag)',
        'CREATE INDEX IF NOT EXISTS idx_videos_thumbnail_failed ON videos(thumbnail_failed)',
        'CREATE INDEX IF NOT EXISTS idx_videos_region ON videos(region)',  # ⭐ Region
    ]:
        try:
            cursor.execute(idx)
        except Exception as e:
            print(f"⚠️ Index warning: {e}")

    conn.commit()
    conn.close()
    print("✅ Video Database initialized successfully")


# ============== Pictures Database ==============
def get_picture_db():
    conn = sqlite3.connect(PICTURES_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_picture_db():
    conn = get_picture_db()
    cursor = conn.cursor()

    for col_def in [
        'source TEXT DEFAULT "local"',
        'language TEXT DEFAULT "english"',
        'star TEXT DEFAULT ""',
        'age_group TEXT DEFAULT ""',
        'subcategory TEXT DEFAULT ""',
        'category_type TEXT DEFAULT ""',
        'category_subtype TEXT DEFAULT ""',
        'category_sub_subtype TEXT DEFAULT ""',
    ]:
        try:
            cursor.execute(f'ALTER TABLE pictures ADD COLUMN {col_def}')
        except:
            pass

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pictures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            folder TEXT DEFAULT '',
            full_path TEXT NOT NULL UNIQUE,
            category TEXT DEFAULT 'Uncategorized',
            star TEXT DEFAULT '',
            age_group TEXT DEFAULT '',
            subcategory TEXT DEFAULT '',
            category_type TEXT DEFAULT '',
            category_subtype TEXT DEFAULT '',
            category_sub_subtype TEXT DEFAULT '',
            language TEXT DEFAULT 'english',
            source TEXT DEFAULT 'local',
            size INTEGER DEFAULT 0,
            size_str TEXT DEFAULT '',
            thumbnail_path TEXT DEFAULT '',
            has_thumbnail INTEGER DEFAULT 0,
            image_width INTEGER DEFAULT 0,
            image_height INTEGER DEFAULT 0,
            file_modified REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    for idx in [
        'CREATE INDEX IF NOT EXISTS idx_pictures_source ON pictures(source)',
        'CREATE INDEX IF NOT EXISTS idx_pictures_star ON pictures(star)',
        'CREATE INDEX IF NOT EXISTS idx_pictures_age_group ON pictures(age_group)',
        'CREATE INDEX IF NOT EXISTS idx_pictures_subcategory ON pictures(subcategory)',
        'CREATE INDEX IF NOT EXISTS idx_pictures_category_type ON pictures(category_type)',
        'CREATE INDEX IF NOT EXISTS idx_pictures_category_subtype ON pictures(category_subtype)',
        'CREATE INDEX IF NOT EXISTS idx_pictures_category_sub_subtype ON pictures(category_sub_subtype)',
        'CREATE INDEX IF NOT EXISTS idx_pictures_has_thumbnail ON pictures(has_thumbnail)',
        'CREATE INDEX IF NOT EXISTS idx_pictures_full_path ON pictures(full_path)',
    ]:
        try:
            cursor.execute(idx)
        except Exception as e:
            print(f"⚠️ Index warning: {e}")

    conn.commit()
    conn.close()
    print("✅ Pictures Database initialized successfully")


# ============================================================
# ⭐ OPTIMIZED: database.json با Cache در حافظه
# ============================================================
_json_lock = threading.RLock()
_json_cache = None
_json_cache_mtime = 0
_json_dirty = False


def _empty_json():
    return {
        "version": 1,
        "videos_root": GENESYS_VIDEOS_DIR,
        "thumbnails_root": GENESYS_THUMBNAILS_DIR,
        "videos": {}
    }


def load_database_json(force_reload=False):
    """⭐ خوندن database.json با cache در حافظه"""
    global _json_cache, _json_cache_mtime

    if not os.path.exists(GENESYS_DATABASE_JSON):
        if _json_cache is None:
            _json_cache = _empty_json()
            _json_cache_mtime = 0
        return _json_cache

    try:
        mtime = os.path.getmtime(GENESYS_DATABASE_JSON)
        # اگه cache معتبره و force_reload نیست، از cache استفاده کن
        if not force_reload and _json_cache is not None and _json_cache_mtime >= mtime:
            return _json_cache

        with open(GENESYS_DATABASE_JSON, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if 'videos' not in data:
            data['videos'] = {}
        _json_cache = data
        _json_cache_mtime = mtime
        return data
    except Exception as e:
        print(f"⚠️ Error reading database.json: {e}")
        if _json_cache is None:
            _json_cache = _empty_json()
        return _json_cache


def save_database_json(data):
    """⭐ ذخیره database.json و invalidate کردن cache"""
    global _json_cache, _json_cache_mtime
    with _json_lock:
        try:
            os.makedirs(os.path.dirname(GENESYS_DATABASE_JSON), exist_ok=True)
            # ⭐ atomic write با temp file
            tmp_path = GENESYS_DATABASE_JSON + '.tmp'
            with open(tmp_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, GENESYS_DATABASE_JSON)
            # cache رو با دیتای جدید آپدیت کن
            _json_cache = data
            try:
                _json_cache_mtime = os.path.getmtime(GENESYS_DATABASE_JSON)
            except:
                _json_cache_mtime = 0
            return True
        except Exception as e:
            print(f"❌ Error saving database.json: {e}")
            return False


def get_video_key(relative_path):
    return relative_path.replace('\\', '/')


# ⭐ OPTIMIZED: batch registration
def register_videos_in_json_batch(entries):
    """
    ⭐ ثبت گروهی ویدیوها در database.json با فقط یک read و write
    entries: list of dicts با کلیدهای:
        relative_path, full_path, size, file_modified,
        width, height, duration, fps, thumbnail_rel
    """
    if not entries:
        return
    data = load_database_json()
    now_iso = datetime.now().isoformat()

    for e in entries:
        key = get_video_key(e['relative_path'])
        existing = data['videos'].get(key, {})

        entry = {
            'filename': os.path.basename(e['relative_path']),
            'relative_path': key,
            'full_path': e['full_path'],
            'size_bytes': e['size'],
            'size_str': format_bytes(e['size']),
            'file_modified': e['file_modified'],
            'width': e.get('width') or existing.get('width', 0),
            'height': e.get('height') or existing.get('height', 0),
            'duration': e.get('duration') or existing.get('duration', 0),
            'fps': e.get('fps') or existing.get('fps', 0),
            'added_at': existing.get('added_at', now_iso),
            'last_seen': now_iso,
        }

        thumb_rel = e.get('thumbnail_rel')
        if thumb_rel:
            thumb_full = os.path.join(GENESYS_THUMBNAILS_DIR, thumb_rel)
            if os.path.exists(thumb_full):
                entry['thumbnail'] = {
                    'filename': os.path.basename(thumb_rel),
                    'relative_path': thumb_rel.replace('\\', '/'),
                    'full_path': thumb_full,
                    'size_bytes': os.path.getsize(thumb_full),
                    'created_at': existing.get('thumbnail', {}).get('created_at', now_iso),
                }
            elif 'thumbnail' in existing:
                entry['thumbnail'] = existing['thumbnail']
        elif 'thumbnail' in existing:
            entry['thumbnail'] = existing['thumbnail']

        data['videos'][key] = entry

    save_database_json(data)


# ⭐ برای سازگاری با کد قدیمی (single register)
def register_video_in_json(relative_path, full_path, size, file_modified,
                           width=0, height=0, duration=0, fps=0,
                           thumbnail_rel=None, source='genesys'):
    if source != 'genesys':
        return
    register_videos_in_json_batch([{
        'relative_path': relative_path,
        'full_path': full_path,
        'size': size,
        'file_modified': file_modified,
        'width': width,
        'height': height,
        'duration': duration,
        'fps': fps,
        'thumbnail_rel': thumbnail_rel,
    }])


def remove_video_from_json(relative_path):
    data = load_database_json()
    key = get_video_key(relative_path)
    if key in data['videos']:
        del data['videos'][key]
        save_database_json(data)
        return True
    return False


# ⭐ OPTIMIZED: بدون file I/O - از cache استفاده می‌کنه
def get_genesys_thumb_keys():
    """
    ⭐ یه set از کلیدهای ویدیوهایی که تامبنیل دارن برمی‌گردونه.
    این تابع رو یک بار قبل از حلقه صدا بزن، بعد در حلقه ازش استفاده کن.
    """
    data = load_database_json()
    keys = set()
    for k, v in data['videos'].items():
        thumb = v.get('thumbnail')
        if thumb and os.path.exists(thumb.get('full_path', '')):
            keys.add(k)
    return keys


def has_thumbnail_in_json(relative_path):
    """(کم استفاده - در حلقه استفاده نکن!)"""
    data = load_database_json()
    key = get_video_key(relative_path)
    entry = data['videos'].get(key)
    if not entry:
        return False
    thumb = entry.get('thumbnail')
    if not thumb:
        return False
    return os.path.exists(thumb.get('full_path', ''))


def cleanup_database_json():
    data = load_database_json()
    to_remove = []
    for key, entry in data['videos'].items():
        if not os.path.exists(entry.get('full_path', '')):
            to_remove.append(key)
        else:
            thumb = entry.get('thumbnail')
            if thumb and not os.path.exists(thumb.get('full_path', '')):
                del entry['thumbnail']

    for key in to_remove:
        del data['videos'][key]

    if to_remove:
        save_database_json(data)
        print(f"🧹 Cleaned {len(to_remove)} stale entries from database.json")

    return len(to_remove)


# ============== Video Scanner ==============
def read_video_data_ini(folder_path):
    ini_path = os.path.join(folder_path, 'data.ini')
    if not os.path.exists(ini_path):
        return None
    try:
        stars = []
        age = ''
        language = ''
        channel = ''
        with open(ini_path, 'r', encoding='utf-8') as f:
            content = f.read()

            match = re.search(r'^[Ss]tars?\s*=\s*(.+)$', content, re.MULTILINE)
            if match:
                stars = [s.strip() for s in match.group(1).split(',') if s.strip()]

            match = re.search(r'^[Aa]ge\s*=\s*(.+)$', content, re.MULTILINE)
            if match:
                age = match.group(1).strip().lower()

            match = re.search(r'^[Ll]anguage\s*=\s*(.+)$', content, re.MULTILINE)
            if match:
                language = match.group(1).strip().lower()

            # ⭐ این خط اضافه شد
            match = re.search(r'^[Cc]hannel\s*=\s*(.+)$', content, re.MULTILINE)
            if match:
                channel = match.group(1).strip()

        result = {}
        if stars:
            result['stars'] = stars
        if age:
            result['age'] = age
        if language:
            result['language'] = language
        if channel:
            result['channel'] = channel
        return result if result else None
    except Exception as e:
        print(f"❌ Error reading data.ini: {e}")
        return None


# ⭐ Region: خوندن region.ini از یک پوشه
def read_region_ini(folder_path):
    ini_path = os.path.join(folder_path, 'region.ini')
    if not os.path.exists(ini_path):
        return None
    try:
        with open(ini_path, 'r', encoding='utf-8') as f:
            content = f.read()
            match = re.search(r'^[Rr]egion\s*=\s*(.+)$', content, re.MULTILINE)
            if match:
                return match.group(1).strip().lower()
        return None
    except Exception as e:
        print(f"❌ Error reading region.ini: {e}")
        return None


@app.route('/api/videos/debug_region')
def debug_region():
    """⭐ چک می‌کنه region.ini کجاها هستن"""
    import os
    found = []
    for root, dirs, files in os.walk(GENESYS_VIDEOS_DIR):
        if 'region.ini' in files:
            ini_path = os.path.join(root, 'region.ini')
            with open(ini_path, 'r', encoding='utf-8') as f:
                content = f.read()
            found.append({
                'folder': root,
                'content': content.strip()
            })
    
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute('SELECT region, COUNT(*) as count FROM videos GROUP BY region')
    db_regions = {row['region']: row['count'] for row in cursor.fetchall()}
    conn.close()
    
    return jsonify({
        'region_ini_files_found': found,
        'db_regions': db_regions,
        'genesys_videos_dir': GENESYS_VIDEOS_DIR,
    })

# ⭐ Region: از پوشه به بالا می‌ره و اولین region.ini رو پیدا می‌کنه
def find_region_for_folder(folder_path, stop_at=None):
    current = folder_path
    stop_at = os.path.abspath(stop_at) if stop_at else None
    for _ in range(15):
        if not current or not os.path.isdir(current):
            break
        region = read_region_ini(current)
        if region:
            return region
        if stop_at and os.path.abspath(current) == stop_at:
            break
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return 'usa'


def scan_video_folders(base_path, folder_prefix=''):
    folder_data = {}
    star_folders = set()
    type_structure = {}

    def scan_folder(path, current_path=''):
        try:
            if not os.path.exists(path):
                return
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                if os.path.isdir(item_path) and item not in ['thumbnails', '__pycache__', '.git']:
                    folder_key = item if not current_path else f"{current_path}/{item}"
                    full_key = f"{folder_prefix}{folder_key}" if folder_prefix else folder_key

                    ini_data = read_video_data_ini(item_path)
                    if ini_data:
                        folder_data[full_key] = ini_data
                        star_folders.add(full_key)
                        star_folders.add(item)

                    if item == 'types':
                        for sub_item in os.listdir(item_path):
                            sub_path = os.path.join(item_path, sub_item)
                            if os.path.isdir(sub_path) and sub_item not in ['thumbnails', '__pycache__', '.git']:
                                if sub_item not in type_structure:
                                    type_structure[sub_item] = {}
                                for sub_sub in os.listdir(sub_path):
                                    sub_sub_path = os.path.join(sub_path, sub_sub)
                                    if os.path.isdir(sub_sub_path) and sub_sub not in ['thumbnails', '__pycache__', '.git']:
                                        if sub_sub not in type_structure[sub_item]:
                                            type_structure[sub_item][sub_sub] = []
                                        for sub_sub_sub in os.listdir(sub_sub_path):
                                            sub_sub_sub_path = os.path.join(sub_sub_path, sub_sub_sub)
                                            if os.path.isdir(sub_sub_sub_path) and sub_sub_sub not in ['thumbnails', '__pycache__', '.git']:
                                                if sub_sub_sub not in type_structure[sub_item][sub_sub]:
                                                    type_structure[sub_item][sub_sub].append(sub_sub_sub)

                    scan_folder(item_path, folder_key)
        except Exception as e:
            print(f"❌ Error scanning: {e}")

    scan_folder(base_path)
    return folder_data, star_folders, type_structure


def parse_video_filename(filename, folder_name=''):
    name_without_ext = os.path.splitext(filename)[0]
    parts = name_without_ext.split('--')
    result = {
        'genre': '',
        'actor': '',
        'title': '',
        'tags': [],
        'category': folder_name if folder_name else 'Uncategorized'
    }
    if len(parts) >= 1:
        result['genre'] = parts[0].strip()
    if len(parts) >= 2:
        result['actor'] = parts[1].strip()
    if len(parts) >= 3:
        result['title'] = parts[2].strip()
    if len(parts) >= 4:
        tags_part = parts[3]
        result['tags'] = re.findall(r'#(\w+)', tags_part)
    return result


def get_video_files(base_path, relative_path=''):
    videos = []
    current_path = os.path.join(base_path, relative_path) if relative_path else base_path
    if not os.path.exists(current_path):
        return videos
    video_extensions = {'.mp4', '.mkv', '.avi', '.mov', '.webm', '.wmv', '.flv'}
    try:
        for item in os.listdir(current_path):
            item_path = os.path.join(current_path, item)
            if os.path.isfile(item_path):
                ext = os.path.splitext(item)[1].lower()
                if ext in video_extensions:
                    video_rel = os.path.join(relative_path, item).replace(os.sep, '/') if relative_path else item
                    videos.append({
                        'filename': item,
                        'relative_path': video_rel,
                        'full_path': item_path,
                        'folder': relative_path.replace('\\', '/') if relative_path else '',
                        'size': os.path.getsize(item_path),
                        'file_modified': os.path.getmtime(item_path)
                    })
            elif os.path.isdir(item_path) and item not in ['thumbnails', '__pycache__', '.git']:
                new_relative = os.path.join(relative_path, item) if relative_path else item
                videos.extend(get_video_files(base_path, new_relative))
    except Exception as e:
        print(f"Error scanning: {e}")
    return videos


# ⭐ OPTIMIZED: استفاده از genesys_thumb_keys به جای has_thumbnail_in_json
def categorize_video(video, folder_data, star_folders, thumb_dir, genesys_thumb_keys=None, base_root=None):
    folder_key = video['folder']

    star = ''
    age_group = ''
    subcategory = ''
    category_type = ''
    category_subtype = ''
    category_sub_subtype = ''
    language = 'english'
    is_actor_folder = False
    channel = ''

    path_parts = folder_key.split('/') if folder_key else []

    for i in range(len(path_parts), 0, -1):
        parent_path = '/'.join(path_parts[:i])
        if parent_path in folder_data:
            ini_data = folder_data[parent_path]
            if ini_data.get('language'):
                language = ini_data['language'].lower()
            if ini_data.get('stars') and not star:
                star = ini_data['stars'][0]
            if ini_data.get('age') and not age_group:
                age_group = ini_data['age'].lower()
            if ini_data.get('channel') and not channel:
                channel = ini_data['channel']
            if ini_data.get('stars') and ini_data.get('age'):
                is_actor_folder = True

    if 'types' in path_parts:
        types_index = path_parts.index('types')
        if len(path_parts) > types_index + 1:
            category_type = path_parts[types_index + 1]
        if len(path_parts) > types_index + 2:
            category_subtype = path_parts[types_index + 2]
        if len(path_parts) > types_index + 3:
            category_sub_subtype = path_parts[types_index + 3]

    if not star and not age_group and not channel:
        if not is_actor_folder:
            if language and language != 'english':
                subcategory = language

        # ⭐ فقط اولین پوشه معنادار رو بگیر (نه آخرین)
        if not subcategory and path_parts:
            for p in path_parts:
                if p not in star_folders and p != 'types' and 'types' not in p:
                    subcategory = p
                    break

    if star or age_group:
        subcategory = ''

    parsed = parse_video_filename(video['filename'], video['folder'])
    if not star and not channel:
        star = parsed['actor']

    thumbnail_name = os.path.splitext(video['relative_path'])[0] + '.jpg'
    source = video.get('source', 'local')

    if source == 'genesys':
        # ⭐ OPTIMIZED: استفاده از set که قبلاً ساخته شده
        if genesys_thumb_keys is not None and video['relative_path'] in genesys_thumb_keys:
            has_thumbnail = 1
        else:
            # fallback: چک فیزیکی
            thumb_full = os.path.join(thumb_dir, thumbnail_name)
            has_thumbnail = 1 if os.path.exists(thumb_full) else 0
    else:
        has_thumbnail = 1 if os.path.exists(os.path.join(thumb_dir, thumbnail_name)) else 0

    # ⭐ Region: از مسیر فایل، اولین region.ini رو پیدا کن
    region = find_region_for_folder(os.path.dirname(video['full_path']), stop_at=base_root)

    return {
        'parsed': parsed,
        'star': star,
        'age_group': age_group,
        'subcategory': subcategory,
        'category_type': category_type,
        'category_subtype': category_subtype,
        'category_sub_subtype': category_sub_subtype,
        'language': language,
        'channel': channel,
        'region': region,
        'thumbnail_name': thumbnail_name,
        'has_thumbnail': has_thumbnail,
    }


# ⭐ OPTIMIZED: sync_videos_to_db کاملاً بازنویسی شده
def sync_videos_to_db():
    conn = get_video_db()
    cursor = conn.cursor()

    local_folder_data, local_star_folders, _ = scan_video_folders(VIDEOS_DIR)

    genesys_folder_data = {}
    genesys_star_folders = set()
    if GENESYS_AVAILABLE and os.path.exists(GENESYS_VIDEOS_DIR):
        genesys_folder_data, genesys_star_folders, _ = scan_video_folders(GENESYS_VIDEOS_DIR)

    all_videos = []

    local_videos = get_video_files(VIDEOS_DIR)
    for v in local_videos:
        v['source'] = 'local'
        v['thumb_dir'] = THUMBNAILS_DIR
        v['folder_data'] = local_folder_data
        v['star_folders'] = local_star_folders
        v['base_root'] = VIDEOS_DIR
    all_videos.extend(local_videos)

    genesys_count = 0
    if GENESYS_AVAILABLE and os.path.exists(GENESYS_VIDEOS_DIR):
        genesys_videos = get_video_files(GENESYS_VIDEOS_DIR)
        for v in genesys_videos:
            v['source'] = 'genesys'
            v['thumb_dir'] = GENESYS_THUMBNAILS_DIR
            v['folder_data'] = genesys_folder_data
            v['star_folders'] = genesys_star_folders
            v['base_root'] = GENESYS_VIDEOS_DIR
        all_videos.extend(genesys_videos)
        genesys_count = len(genesys_videos)

    print(f"✅ Found {len(all_videos)} videos ({len(local_videos)} local, {genesys_count} genesys)")

    # ⭐ OPTIMIZED: یک بار set از thumb keys بساز
    genesys_thumb_keys = get_genesys_thumb_keys() if GENESYS_AVAILABLE else set()

    cursor.execute('SELECT full_path, source FROM videos')
    existing_videos = {(row['full_path'], row['source'] or 'local') for row in cursor.fetchall()}

    new_count = 0
    updated_count = 0

    # ⭐ OPTIMIZED: لیست entries برای JSON batch
    genesys_json_entries = []

    for video in all_videos:
        source = video.get('source', 'local')
        thumb_dir = video.get('thumb_dir', THUMBNAILS_DIR)
        folder_data = video.get('folder_data', {})
        star_folders = video.get('star_folders', set())
        base_root = video.get('base_root', None)

        info = categorize_video(video, folder_data, star_folders, thumb_dir, genesys_thumb_keys, base_root)
        parsed = info['parsed']

        # ⭐ جمع‌آوری برای batch (نه write فوری!)
        if source == 'genesys':
            genesys_json_entries.append({
                'relative_path': video['relative_path'],
                'full_path': video['full_path'],
                'size': video['size'],
                'file_modified': video['file_modified'],
            })

        if (video['full_path'], source) in existing_videos:
            cursor.execute('''
                UPDATE videos 
                SET filename=?, folder=?, genre=?, actor=?, title=?, 
                    category=?, star=?, subcategory=?, age_group=?,
                    category_type=?, category_subtype=?, category_sub_subtype=?,
                    language=?, channel=?, region=?, size=?, size_str=?, file_modified=?,
                    has_thumbnail=?, thumbnail_path=?,
                    updated_at=CURRENT_TIMESTAMP
                WHERE full_path=? AND source=?
            ''', (
                video['filename'], video['folder'], parsed['genre'], parsed['actor'],
                parsed['title'], parsed['category'], info['star'], info['subcategory'], info['age_group'],
                info['category_type'], info['category_subtype'], info['category_sub_subtype'],
                info['language'], info['channel'], info['region'], video['size'], format_bytes(video['size']),
                video['file_modified'], info['has_thumbnail'], info['thumbnail_name'],
                video['full_path'], source
            ))
            updated_count += 1
        else:
            cursor.execute('''
                INSERT INTO videos (filename, folder, full_path, genre, actor, title, 
                                   category, star, subcategory, age_group,
                                   category_type, category_subtype, category_sub_subtype,
                                   language, channel, region, size, size_str, thumbnail_path,
                                   has_thumbnail, source, file_modified)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                video['filename'], video['folder'], video['full_path'],
                parsed['genre'], parsed['actor'], parsed['title'],
                parsed['category'], info['star'], info['subcategory'], info['age_group'],
                info['category_type'], info['category_subtype'], info['category_sub_subtype'],
                info['language'], info['channel'], info['region'], video['size'], format_bytes(video['size']),
                info['thumbnail_name'], info['has_thumbnail'], source, video['file_modified']
            ))

            video_id = cursor.lastrowid
            for tag in parsed['tags']:
                cursor.execute('INSERT OR IGNORE INTO video_tags (video_id, tag) VALUES (?, ?)',
                             (video_id, tag))
            new_count += 1

    # ⭐ یک بار برای همه ویدیوهای genesys، JSON رو بنویس
    if genesys_json_entries:
        register_videos_in_json_batch(genesys_json_entries)

    current_keys = {(v['full_path'], v.get('source', 'local')) for v in all_videos}

    for path, src in existing_videos:
        if (path, src) not in current_keys:
            cursor.execute('SELECT thumbnail_path, folder, filename FROM videos WHERE full_path = ? AND source = ?', (path, src))
            row = cursor.fetchone()
            if row and row['thumbnail_path']:
                thumb_base = GENESYS_THUMBNAILS_DIR if src == 'genesys' else THUMBNAILS_DIR
                thumb_path = os.path.join(thumb_base, row['thumbnail_path'])
                if os.path.exists(thumb_path):
                    try:
                        os.remove(thumb_path)
                    except:
                        pass

                if src == 'genesys':
                    rel = f"{row['folder']}/{row['filename']}" if row['folder'] else row['filename']
                    remove_video_from_json(rel)

            cursor.execute('DELETE FROM videos WHERE full_path = ? AND source = ?', (path, src))

    conn.commit()
    conn.close()

    if GENESYS_AVAILABLE:
        cleanup_database_json()

    print(f"✅ Video sync: {new_count} new, {updated_count} updated")
    return new_count, updated_count


# ============== Pictures Scanner ==============
def read_picture_data_ini(folder_path):
    ini_path = os.path.join(folder_path, 'data.ini')
    if not os.path.exists(ini_path):
        return None
    try:
        stars = []
        age = ''
        with open(ini_path, 'r', encoding='utf-8') as f:
            content = f.read()
            match = re.search(r'^[Ss]tars?\s*=\s*(.+)$', content, re.MULTILINE)
            if match:
                stars = [s.strip() for s in match.group(1).split(',') if s.strip()]
            match = re.search(r'^[Aa]ge\s*=\s*(.+)$', content, re.MULTILINE)
            if match:
                age = match.group(1).strip().lower()
        result = {}
        if stars:
            result['stars'] = stars
        if age:
            result['age'] = age
        return result if result else None
    except Exception as e:
        print(f"❌ Error reading data.ini: {e}")
        return None


def scan_picture_folders(base_path):
    folder_data = {}
    star_folders = set()
    type_structure = {}

    def scan_folder(path, current_path=''):
        try:
            if not os.path.exists(path):
                return
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                if os.path.isdir(item_path) and item not in ['thumbnails', '__pycache__', '.git']:
                    folder_key = item if not current_path else f"{current_path}/{item}"
                    ini_data = read_picture_data_ini(item_path)
                    if ini_data:
                        folder_data[folder_key] = ini_data
                        star_folders.add(item)

                    if item == 'types':
                        for sub_item in os.listdir(item_path):
                            sub_path = os.path.join(item_path, sub_item)
                            if os.path.isdir(sub_path) and sub_item not in ['thumbnails', '__pycache__', '.git']:
                                if sub_item not in type_structure:
                                    type_structure[sub_item] = {}
                                for sub_sub in os.listdir(sub_path):
                                    sub_sub_path = os.path.join(sub_path, sub_sub)
                                    if os.path.isdir(sub_sub_path) and sub_sub not in ['thumbnails', '__pycache__', '.git']:
                                        if sub_sub not in type_structure[sub_item]:
                                            type_structure[sub_item][sub_sub] = []
                                        for sub_sub_sub in os.listdir(sub_sub_path):
                                            sub_sub_sub_path = os.path.join(sub_sub_path, sub_sub_sub)
                                            if os.path.isdir(sub_sub_sub_path) and sub_sub_sub not in ['thumbnails', '__pycache__', '.git']:
                                                if sub_sub_sub not in type_structure[sub_item][sub_sub]:
                                                    type_structure[sub_item][sub_sub].append(sub_sub_sub)
                    scan_folder(item_path, folder_key)
        except Exception as e:
            print(f"❌ Error scanning pictures: {e}")

    scan_folder(base_path)
    return folder_data, star_folders, type_structure


def get_picture_files(base_path, relative_path=''):
    pictures = []
    current_path = os.path.join(base_path, relative_path) if relative_path else base_path
    if not os.path.exists(current_path):
        return pictures
    image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp', '.tiff', '.ico'}
    try:
        for item in os.listdir(current_path):
            item_path = os.path.join(current_path, item)
            if os.path.isfile(item_path):
                ext = os.path.splitext(item)[1].lower()
                if ext in image_extensions:
                    pic_rel = os.path.join(relative_path, item).replace(os.sep, '/') if relative_path else item
                    pictures.append({
                        'filename': item,
                        'relative_path': pic_rel,
                        'full_path': item_path,
                        'folder': relative_path.replace('\\', '/') if relative_path else '',
                        'size': os.path.getsize(item_path),
                        'file_modified': os.path.getmtime(item_path)
                    })
            elif os.path.isdir(item_path) and item not in ['thumbnails', '__pycache__', '.git']:
                new_relative = os.path.join(relative_path, item) if relative_path else item
                pictures.extend(get_picture_files(base_path, new_relative))
    except Exception as e:
        print(f"Error scanning pictures: {e}")
    return pictures


def categorize_picture(pic, folder_data, star_folders, thumb_dir):
    folder_key = pic['folder']
    star = ''
    age_group = ''
    subcategory = ''
    category_type = ''
    category_subtype = ''
    category_sub_subtype = ''

    path_parts = folder_key.split('/') if folder_key else []

    for i in range(len(path_parts), 0, -1):
        parent_path = '/'.join(path_parts[:i])
        if parent_path in folder_data:
            ini_data = folder_data[parent_path]
            if ini_data.get('stars'):
                star = ini_data['stars'][0]
            if ini_data.get('age'):
                age_group = ini_data['age'].lower()
            break

    if 'types' in path_parts:
        types_index = path_parts.index('types')
        if len(path_parts) > types_index + 1:
            category_type = path_parts[types_index + 1]
        if len(path_parts) > types_index + 2:
            category_subtype = path_parts[types_index + 2]
        if len(path_parts) > types_index + 3:
            category_sub_subtype = path_parts[types_index + 3]

    if path_parts:
        last_folder = path_parts[-1]
        if last_folder in star_folders or last_folder == 'types' or 'types' in path_parts:
            if len(path_parts) > 1:
                parent_folder = path_parts[-2]
                if parent_folder not in star_folders and parent_folder != 'types' and 'types' not in parent_folder:
                    subcategory = parent_folder
        else:
            subcategory = last_folder

    if not subcategory and path_parts:
        for p in reversed(path_parts):
            if p not in star_folders and p != 'types' and 'types' not in p:
                subcategory = p
                break

    thumbnail_name = os.path.splitext(pic['relative_path'])[0] + '.jpg'
    has_thumbnail = 1 if os.path.exists(os.path.join(thumb_dir, thumbnail_name)) else 0

    return {
        'star': star,
        'age_group': age_group,
        'subcategory': subcategory,
        'category_type': category_type,
        'category_subtype': category_subtype,
        'category_sub_subtype': category_sub_subtype,
        'thumbnail_name': thumbnail_name,
        'has_thumbnail': has_thumbnail,
    }


def sync_pictures_to_db():
    conn = get_picture_db()
    cursor = conn.cursor()

    local_folder_data, local_star_folders, _ = scan_picture_folders(PICTURES_DIR)

    genesys_folder_data = {}
    genesys_star_folders = set()
    if GENESYS_AVAILABLE and os.path.exists(GENESYS_PICTURES_DIR):
        genesys_folder_data, genesys_star_folders, _ = scan_picture_folders(GENESYS_PICTURES_DIR)

    all_pictures = []

    local_pics = get_picture_files(PICTURES_DIR)
    for p in local_pics:
        p['source'] = 'local'
        p['thumb_dir'] = PICTURES_THUMBNAILS_DIR
        p['folder_data'] = local_folder_data
        p['star_folders'] = local_star_folders
    all_pictures.extend(local_pics)

    genesys_pic_count = 0
    if GENESYS_AVAILABLE and os.path.exists(GENESYS_PICTURES_DIR):
        genesys_pics = get_picture_files(GENESYS_PICTURES_DIR)
        for p in genesys_pics:
            p['source'] = 'genesys'
            p['thumb_dir'] = GENESYS_PICTURES_THUMBNAILS_DIR
            p['folder_data'] = genesys_folder_data
            p['star_folders'] = genesys_star_folders
        all_pictures.extend(genesys_pics)
        genesys_pic_count = len(genesys_pics)

    print(f"✅ Found {len(all_pictures)} pictures ({len(local_pics)} local, {genesys_pic_count} genesys)")

    cursor.execute('SELECT full_path, source FROM pictures')
    existing = {(row['full_path'], row['source'] or 'local') for row in cursor.fetchall()}

    new_count = 0
    updated_count = 0

    for pic in all_pictures:
        source = pic.get('source', 'local')
        thumb_dir = pic.get('thumb_dir', PICTURES_THUMBNAILS_DIR)
        folder_data = pic.get('folder_data', {})
        star_folders = pic.get('star_folders', set())

        info = categorize_picture(pic, folder_data, star_folders, thumb_dir)

        if (pic['full_path'], source) in existing:
            cursor.execute('''
                UPDATE pictures 
                SET filename=?, folder=?, category=?, star=?, age_group=?,
                    subcategory=?, category_type=?, category_subtype=?, category_sub_subtype=?,
                    size=?, size_str=?, file_modified=?, updated_at=CURRENT_TIMESTAMP
                WHERE full_path=? AND source=?
            ''', (
                pic['filename'], pic['folder'],
                pic['folder'] if pic['folder'] else 'Uncategorized',
                info['star'], info['age_group'],
                info['subcategory'], info['category_type'], info['category_subtype'], info['category_sub_subtype'],
                pic['size'], format_bytes(pic['size']),
                pic['file_modified'], pic['full_path'], source
            ))
            updated_count += 1
        else:
            img_width = 0
            img_height = 0
            try:
                with Image.open(pic['full_path']) as img:
                    img_width, img_height = img.size
            except:
                pass

            cursor.execute('''
                INSERT INTO pictures (filename, folder, full_path, category, star, age_group,
                                   subcategory, category_type, category_subtype, category_sub_subtype,
                                   size, size_str, thumbnail_path, has_thumbnail,
                                   image_width, image_height, file_modified, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                pic['filename'], pic['folder'], pic['full_path'],
                pic['folder'] if pic['folder'] else 'Uncategorized',
                info['star'], info['age_group'],
                info['subcategory'], info['category_type'], info['category_subtype'], info['category_sub_subtype'],
                pic['size'], format_bytes(pic['size']),
                info['thumbnail_name'], info['has_thumbnail'],
                img_width, img_height, pic['file_modified'], source
            ))
            new_count += 1

    current_keys = {(p['full_path'], p.get('source', 'local')) for p in all_pictures}
    for path, src in existing:
        if (path, src) not in current_keys:
            cursor.execute('SELECT thumbnail_path FROM pictures WHERE full_path = ? AND source = ?', (path, src))
            row = cursor.fetchone()
            if row and row['thumbnail_path']:
                thumb_base = GENESYS_PICTURES_THUMBNAILS_DIR if src == 'genesys' else PICTURES_THUMBNAILS_DIR
                thumb_path = os.path.join(thumb_base, row['thumbnail_path'])
                if os.path.exists(thumb_path):
                    try:
                        os.remove(thumb_path)
                    except:
                        pass
            cursor.execute('DELETE FROM pictures WHERE full_path = ? AND source = ?', (path, src))

    conn.commit()
    conn.close()

    print(f"✅ Picture sync: {new_count} new, {updated_count} updated")
    return new_count, updated_count


# ============== Filtered Retrieval ==============
def get_filtered_videos(search='', category='', star='', subcategory='', age_group='',
                        category_type='', category_subtype='', category_sub_subtype='', 
                        channel='', region=''):
    conn = get_video_db()
    cursor = conn.cursor()

    query = '''
        SELECT DISTINCT v.*, GROUP_CONCAT(vt.tag) as tags_str
        FROM videos v
        LEFT JOIN video_tags vt ON v.id = vt.video_id
        WHERE 1=1
    '''
    params = []

    if search:
        query += ''' AND (v.title LIKE ? OR v.actor LIKE ? 
                         OR v.category LIKE ? OR v.filename LIKE ? OR v.star LIKE ? 
                         OR v.subcategory LIKE ? OR v.age_group LIKE ? 
                         OR v.category_type LIKE ? OR v.category_subtype LIKE ? 
                         OR v.category_sub_subtype LIKE ? OR v.channel LIKE ?)'''
        search_param = f'%{search}%'
        params.extend([search_param] * 11)

    if category:
        query += ' AND v.subcategory = ?'
        params.append(category)
    if star:
        query += ' AND v.star = ?'
        params.append(star)
    if subcategory:
        query += ' AND v.subcategory = ?'
        params.append(subcategory)
    if age_group:
        query += ' AND v.age_group = ?'
        params.append(age_group)
    if category_type:
        query += ' AND v.category_type = ?'
        params.append(category_type)
    if category_subtype:
        query += ' AND v.category_subtype = ?'
        params.append(category_subtype)
    if category_sub_subtype:
        query += ' AND v.category_sub_subtype = ?'
        params.append(category_sub_subtype)
    if channel:
        query += ' AND v.channel = ?'
        params.append(channel)
    # ⭐ Region filter
    if region:
        query += ' AND v.region = ?'
        params.append(region)

    query += ' GROUP BY v.id ORDER BY v.subcategory, v.title, v.filename'
    cursor.execute(query, params)

    videos = []
    for row in cursor.fetchall():
        video = dict(row)
        video['tags'] = video['tags_str'].split(',') if video['tags_str'] else []
        if 'tags_str' in video:
            del video['tags_str']

        source = video.get('source', 'local') or 'local'
        folder_prefix = f"{row['folder']}/" if row['folder'] else ''

        if source == 'genesys':
            video['video_url'] = f"/videos/genesys/{folder_prefix}{row['filename']}"
            video['thumbnail'] = f"/thumbnails/genesys/{row['thumbnail_path']}" if row['has_thumbnail'] and row['thumbnail_path'] else None
            video['source_label'] = 'Genesys Server'
        else:
            video['video_url'] = f"/videos/{folder_prefix}{row['filename']}"
            video['thumbnail'] = f"/thumbnails/{row['thumbnail_path']}" if row['has_thumbnail'] and row['thumbnail_path'] else None
            video['source_label'] = None

        videos.append(video)

    conn.close()
    return videos


def get_filtered_pictures(search='', category='', star='', age_group='', subcategory='',
                          category_type='', category_subtype='', category_sub_subtype=''):
    conn = get_picture_db()
    cursor = conn.cursor()

    query = 'SELECT DISTINCT p.* FROM pictures p WHERE 1=1'
    params = []

    if search:
        query += ''' AND (p.filename LIKE ? OR p.category LIKE ? OR p.subcategory LIKE ? 
                         OR p.star LIKE ? OR p.age_group LIKE ?)'''
        search_param = f'%{search}%'
        params.extend([search_param] * 5)
    if category:
        query += ' AND p.subcategory = ?'
        params.append(category)
    if star:
        query += ' AND p.star = ?'
        params.append(star)
    if age_group:
        query += ' AND p.age_group = ?'
        params.append(age_group)
    if subcategory:
        query += ' AND p.subcategory = ?'
        params.append(subcategory)
    if category_type:
        query += ' AND p.category_type = ?'
        params.append(category_type)
    if category_subtype:
        query += ' AND p.category_subtype = ?'
        params.append(category_subtype)
    if category_sub_subtype:
        query += ' AND p.category_sub_subtype = ?'
        params.append(category_sub_subtype)

    query += ' ORDER BY p.category, p.filename'
    cursor.execute(query, params)

    pictures = []
    for row in cursor.fetchall():
        pic = dict(row)
        source = pic.get('source', 'local') or 'local'
        folder_prefix = f"{row['folder']}/" if row['folder'] else ''

        if source == 'genesys':
            pic['image_url'] = f"/pictures/genesys/{folder_prefix}{row['filename']}"
            pic['thumbnail'] = f"/pictures_thumbnails/genesys/{row['thumbnail_path']}" if row['has_thumbnail'] and row['thumbnail_path'] else None
            pic['source_label'] = 'Genesys Server'
        else:
            pic['image_url'] = f"/pictures/{folder_prefix}{row['filename']}"
            pic['thumbnail'] = f"/pictures_thumbnails/{row['thumbnail_path']}" if row['has_thumbnail'] and row['thumbnail_path'] else None
            pic['source_label'] = None

        pictures.append(pic)

    conn.close()
    return pictures


# ============== Helper Queries ==============
def get_video_languages():
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT language FROM videos WHERE language != "english" AND language != "" ORDER BY language')
    result = [row['language'] for row in cursor.fetchall()]
    conn.close()
    return result


def get_picture_stars():
    conn = get_picture_db()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT star FROM pictures WHERE star != "" ORDER BY star')
    result = [row['star'] for row in cursor.fetchall()]
    conn.close()
    return result


def get_picture_age_groups():
    conn = get_picture_db()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT age_group FROM pictures WHERE age_group != "" ORDER BY age_group')
    result = [row['age_group'] for row in cursor.fetchall()]
    conn.close()
    return result


def get_video_categories():
    conn = get_video_db()
    cursor = conn.cursor()

    cursor.execute('SELECT DISTINCT star FROM videos WHERE star != ""')
    stars = [row['star'] for row in cursor.fetchall()]
    cursor.execute('SELECT DISTINCT category_type FROM videos WHERE category_type != ""')
    types = [row['category_type'] for row in cursor.fetchall()]
    cursor.execute('SELECT DISTINCT category_subtype FROM videos WHERE category_subtype != ""')
    subtypes = [row['category_subtype'] for row in cursor.fetchall()]
    cursor.execute('SELECT DISTINCT category_sub_subtype FROM videos WHERE category_sub_subtype != ""')
    sub_subtypes = [row['category_sub_subtype'] for row in cursor.fetchall()]
    cursor.execute('SELECT DISTINCT subcategory FROM videos WHERE subcategory != ""')
    all_subs = [row['subcategory'] for row in cursor.fetchall()]
    cursor.execute('SELECT DISTINCT channel FROM videos WHERE channel != ""')
    channels = [row['channel'] for row in cursor.fetchall()]

    result = []
    for sub in all_subs:
        if (sub not in stars and sub not in types and sub not in subtypes and
            sub not in sub_subtypes and sub not in channels and sub != 'types'):
            result.append(sub)

    cursor.execute('SELECT DISTINCT language FROM videos WHERE language != "english" AND language != ""')
    languages = [row['language'] for row in cursor.fetchall()]
    for lang in languages:
        if lang not in result and lang not in stars and lang not in types and lang not in channels:
            result.append(lang)

    conn.close()
    return sorted(result)


def get_video_channels():
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT channel FROM videos WHERE channel != "" ORDER BY channel')
    result = [row['channel'] for row in cursor.fetchall()]
    conn.close()
    return result


def get_video_type_structure():
    conn = get_video_db()
    cursor = conn.cursor()

    cursor.execute('SELECT DISTINCT category_type FROM videos WHERE category_type != "" ORDER BY category_type')
    types = [row['category_type'] for row in cursor.fetchall()]

    result = {}
    for type_name in types:
        cursor.execute('SELECT DISTINCT category_subtype FROM videos WHERE category_type = ? AND category_subtype != "" ORDER BY category_subtype', (type_name,))
        subtypes = [row['category_subtype'] for row in cursor.fetchall()]
        result[type_name] = {}
        for subtype in subtypes:
            cursor.execute('SELECT DISTINCT category_sub_subtype FROM videos WHERE category_type = ? AND category_subtype = ? AND category_sub_subtype != "" ORDER BY category_sub_subtype', (type_name, subtype))
            sub_subtypes = [row['category_sub_subtype'] for row in cursor.fetchall()]
            result[type_name][subtype] = sub_subtypes

    conn.close()
    return result


def get_video_stars():
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT star FROM videos WHERE star != "" ORDER BY star')
    result = [row['star'] for row in cursor.fetchall()]
    conn.close()
    return result


def get_video_actors():
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT actor FROM videos WHERE actor != "" ORDER BY actor')
    result = [row['actor'] for row in cursor.fetchall()]
    conn.close()
    return result


def get_video_tags():
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT tag FROM video_tags ORDER BY tag')
    result = [row['tag'] for row in cursor.fetchall()]
    conn.close()
    return result


def get_video_age_groups():
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT age_group FROM videos WHERE age_group != "" ORDER BY age_group')
    result = [row['age_group'] for row in cursor.fetchall()]
    conn.close()
    return result


def get_video_item_counts(field):
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute(f'SELECT {field}, COUNT(*) as count FROM videos WHERE {field} != "" GROUP BY {field}')
    result = {row[field]: row['count'] for row in cursor.fetchall()}
    conn.close()
    return result


# ⭐ Region counts
def get_video_region_counts():
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute('SELECT region, COUNT(*) as count FROM videos GROUP BY region')
    result = {row['region']: row['count'] for row in cursor.fetchall()}
    conn.close()
    return result


def get_video_type_counts():
    conn = get_video_db()
    cursor = conn.cursor()
    result = {}

    cursor.execute('SELECT category_type, COUNT(*) as count FROM videos WHERE category_type != "" GROUP BY category_type')
    for row in cursor.fetchall():
        if row['category_type'] not in result:
            result[row['category_type']] = {'count': 0, 'subtypes': {}}
        result[row['category_type']]['count'] = row['count']

    cursor.execute('SELECT category_type, category_subtype, COUNT(*) as count FROM videos WHERE category_type != "" AND category_subtype != "" GROUP BY category_type, category_subtype')
    for row in cursor.fetchall():
        if row['category_type'] not in result:
            result[row['category_type']] = {'count': 0, 'subtypes': {}}
        if row['category_subtype'] not in result[row['category_type']]['subtypes']:
            result[row['category_type']]['subtypes'][row['category_subtype']] = {'count': 0, 'sub_subtypes': {}}
        result[row['category_type']]['subtypes'][row['category_subtype']]['count'] = row['count']

    cursor.execute('SELECT category_type, category_subtype, category_sub_subtype, COUNT(*) as count FROM videos WHERE category_type != "" AND category_subtype != "" AND category_sub_subtype != "" GROUP BY category_type, category_subtype, category_sub_subtype')
    for row in cursor.fetchall():
        if row['category_type'] not in result:
            result[row['category_type']] = {'count': 0, 'subtypes': {}}
        if row['category_subtype'] not in result[row['category_type']]['subtypes']:
            result[row['category_type']]['subtypes'][row['category_subtype']] = {'count': 0, 'sub_subtypes': {}}
        result[row['category_type']]['subtypes'][row['category_subtype']]['sub_subtypes'][row['category_sub_subtype']] = row['count']

    conn.close()
    return result


@app.route('/api/videos/mark_thumbnail_failed', methods=['POST'])
def mark_thumbnail_failed():
    data = request.json or {}
    video_id = data.get('video_id')
    if not video_id:
        return jsonify({'status': 'error'}), 400

    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE videos 
        SET thumbnail_failed = COALESCE(thumbnail_failed, 0) + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    ''', (video_id,))
    conn.commit()
    conn.close()
    return jsonify({'status': 'ok'})

def get_videos_without_thumbnails():
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT v.*, GROUP_CONCAT(vt.tag) as tags_str
        FROM videos v
        LEFT JOIN video_tags vt ON v.id = vt.video_id
        WHERE v.has_thumbnail = 0 AND (v.thumbnail_failed IS NULL OR v.thumbnail_failed < 2)
        GROUP BY v.id
    ''')

    videos = []
    for row in cursor.fetchall():
        video = dict(row)
        video['tags'] = video['tags_str'].split(',') if video['tags_str'] else []
        if 'tags_str' in video:
            del video['tags_str']

        source = video.get('source', 'local') or 'local'
        folder_prefix = f"{row['folder']}/" if row['folder'] else ''

        if source == 'genesys':
            video['video_url'] = f"/videos/genesys/{folder_prefix}{row['filename']}"
        else:
            video['video_url'] = f"/videos/{folder_prefix}{row['filename']}"

        video['source'] = source
        videos.append(video)

    conn.close()
    return videos


def get_pictures_without_thumbnails():
    conn = get_picture_db()
    cursor = conn.cursor()
    cursor.execute('SELECT p.* FROM pictures p WHERE p.has_thumbnail = 0 ORDER BY p.id')

    pictures = []
    for row in cursor.fetchall():
        pic = dict(row)
        source = pic.get('source', 'local') or 'local'
        folder_prefix = f"{row['folder']}/" if row['folder'] else ''

        if source == 'genesys':
            pic['image_url'] = f"/pictures/genesys/{folder_prefix}{row['filename']}"
        else:
            pic['image_url'] = f"/pictures/{folder_prefix}{row['filename']}"

        pic['source'] = source
        pictures.append(pic)

    conn.close()
    return pictures


def update_picture_dimensions(filename, width, height):
    conn = get_picture_db()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE pictures 
        SET image_width = ?, image_height = ?, updated_at = CURRENT_TIMESTAMP
        WHERE filename = ?
    ''', (width, height, filename))
    conn.commit()
    conn.close()


def get_picture_categories():
    conn = get_picture_db()
    cursor = conn.cursor()

    cursor.execute('SELECT DISTINCT star FROM pictures WHERE star != ""')
    stars = [row['star'] for row in cursor.fetchall()]
    cursor.execute('SELECT DISTINCT category_type FROM pictures WHERE category_type != ""')
    types = [row['category_type'] for row in cursor.fetchall()]
    cursor.execute('SELECT DISTINCT category_subtype FROM pictures WHERE category_subtype != ""')
    subtypes = [row['category_subtype'] for row in cursor.fetchall()]
    cursor.execute('SELECT DISTINCT category_sub_subtype FROM pictures WHERE category_sub_subtype != ""')
    sub_subtypes = [row['category_sub_subtype'] for row in cursor.fetchall()]
    cursor.execute('SELECT DISTINCT subcategory FROM pictures WHERE subcategory != ""')
    all_subs = [row['subcategory'] for row in cursor.fetchall()]

    result = []
    for sub in all_subs:
        if (sub not in stars and sub not in types and sub not in subtypes and
            sub not in sub_subtypes and sub != 'types'):
            result.append(sub)

    conn.close()
    return sorted(result)


def get_picture_type_structure():
    conn = get_picture_db()
    cursor = conn.cursor()

    cursor.execute('SELECT DISTINCT category_type FROM pictures WHERE category_type != "" ORDER BY category_type')
    types = [row['category_type'] for row in cursor.fetchall()]

    result = {}
    for type_name in types:
        cursor.execute('SELECT DISTINCT category_subtype FROM pictures WHERE category_type = ? AND category_subtype != "" ORDER BY category_subtype', (type_name,))
        subtypes = [row['category_subtype'] for row in cursor.fetchall()]
        result[type_name] = {}
        for subtype in subtypes:
            cursor.execute('SELECT DISTINCT category_sub_subtype FROM pictures WHERE category_type = ? AND category_subtype = ? AND category_sub_subtype != "" ORDER BY category_sub_subtype', (type_name, subtype))
            sub_subtypes = [row['category_sub_subtype'] for row in cursor.fetchall()]
            result[type_name][subtype] = sub_subtypes

    conn.close()
    return result


def get_picture_item_counts(field):
    conn = get_picture_db()
    cursor = conn.cursor()
    cursor.execute(f'SELECT {field}, COUNT(*) as count FROM pictures WHERE {field} != "" GROUP BY {field}')
    result = {row[field]: row['count'] for row in cursor.fetchall()}
    conn.close()
    return result


def get_picture_type_counts():
    conn = get_picture_db()
    cursor = conn.cursor()
    result = {}

    cursor.execute('SELECT category_type, COUNT(*) as count FROM pictures WHERE category_type != "" GROUP BY category_type')
    for row in cursor.fetchall():
        if row['category_type'] not in result:
            result[row['category_type']] = {'count': 0, 'subtypes': {}}
        result[row['category_type']]['count'] = row['count']

    cursor.execute('SELECT category_type, category_subtype, COUNT(*) as count FROM pictures WHERE category_type != "" AND category_subtype != "" GROUP BY category_type, category_subtype')
    for row in cursor.fetchall():
        if row['category_type'] not in result:
            result[row['category_type']] = {'count': 0, 'subtypes': {}}
        if row['category_subtype'] not in result[row['category_type']]['subtypes']:
            result[row['category_type']]['subtypes'][row['category_subtype']] = {'count': 0, 'sub_subtypes': {}}
        result[row['category_type']]['subtypes'][row['category_subtype']]['count'] = row['count']

    cursor.execute('SELECT category_type, category_subtype, category_sub_subtype, COUNT(*) as count FROM pictures WHERE category_type != "" AND category_subtype != "" AND category_sub_subtype != "" GROUP BY category_type, category_subtype, category_sub_subtype')
    for row in cursor.fetchall():
        if row['category_type'] not in result:
            result[row['category_type']] = {'count': 0, 'subtypes': {}}
        if row['category_subtype'] not in result[row['category_type']]['subtypes']:
            result[row['category_type']]['subtypes'][row['category_subtype']] = {'count': 0, 'sub_subtypes': {}}
        result[row['category_type']]['subtypes'][row['category_subtype']]['sub_subtypes'][row['category_sub_subtype']] = row['count']

    conn.close()
    return result


# ============== Common ==============
def format_bytes(num):
    if num <= 0:
        return "0 B"
    units = ['B', 'KB', 'MB', 'GB', 'TB']
    i = 0
    while num >= 1024 and i < len(units) - 1:
        num /= 1024
        i += 1
    return f"{num:.1f} {units[i]}"


def resize_thumbnail(image_data):
    try:
        img = Image.open(io.BytesIO(base64.b64decode(image_data)))
        img.thumbnail((THUMBNAIL_MAX_WIDTH, THUMBNAIL_MAX_HEIGHT), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        if img.mode in ('RGBA', 'P'):
            img = img.convert('RGB')
        img.save(buffer, format='JPEG', quality=85)
        return base64.b64encode(buffer.getvalue()).decode('utf-8')
    except Exception as e:
        print(f"Error resizing thumbnail: {e}")
        return None


# ⭐ OPTIMIZED: تابع مشترک برای ساختن metadata فیلترها (کاهش کد تکراری + سریع‌تر)
def build_video_filter_metadata():
    return {
        'categories': get_video_categories(),
        'languages': get_video_languages(),
        'type_structure': get_video_type_structure(),
        'stars': get_video_stars(),
        'age_groups': get_video_age_groups(),
        'channels': get_video_channels(),
        'category_counts': get_video_item_counts('subcategory'),
        'type_counts': get_video_type_counts(),
        'star_counts': get_video_item_counts('star'),
        'age_group_counts': get_video_item_counts('age_group'),
        'channel_counts': get_video_item_counts('channel'),
        'region_counts': get_video_region_counts(),  # ⭐ Region
    }


def build_picture_filter_metadata():
    return {
        'categories': get_picture_categories(),
        'type_structure': get_picture_type_structure(),
        'stars': get_picture_stars(),
        'age_groups': get_picture_age_groups(),
        'category_counts': get_picture_item_counts('subcategory'),
        'type_counts': get_picture_type_counts(),
        'star_counts': get_picture_item_counts('star'),
        'age_group_counts': get_picture_item_counts('age_group'),
    }


# ============== Flask Routes ==============
@app.route("/")
def index():
    return render_template("Main.html")


@app.route('/api/videos')
def api_videos():
    try:
        search = request.args.get('search', '').lower()
        category = request.args.get('category', '')
        actor = request.args.get('actor', '')
        star = request.args.get('star', '')
        subcategory = request.args.get('subcategory', '')
        age_group = request.args.get('age_group', '')
        category_type = request.args.get('category_type', '')
        category_subtype = request.args.get('category_subtype', '')
        category_sub_subtype = request.args.get('category_sub_subtype', '')
        tag = request.args.get('tag', '')
        channel = request.args.get('channel', '')
        region = request.args.get('region', '')  # ⭐ Region

        videos = get_filtered_videos(search, category, star, subcategory, age_group,
                                     category_type, category_subtype, category_sub_subtype, 
                                     channel, region)
        videos = detect_duplicates(videos)

        response = {'items': videos, 'total': len(videos)}
        response.update(build_video_filter_metadata())
        return jsonify(response)
    except Exception as e:
        print(f"❌ Error in /api/videos: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ⭐ OPTIMIZED: endpoint سبک برای Sidebar که فقط metadata برمی‌گردونه
@app.route('/api/videos/filters')
def api_video_filters():
    try:
        return jsonify(build_video_filter_metadata())
    except Exception as e:
        print(f"❌ Error in /api/videos/filters: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/pictures/filters')
def api_picture_filters():
    try:
        return jsonify(build_picture_filter_metadata())
    except Exception as e:
        print(f"❌ Error in /api/pictures/filters: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/videos/missing-thumbnails')
def video_missing_thumbnails():
    videos = get_videos_without_thumbnails()
    return jsonify({'items': videos, 'count': len(videos)})


@app.route('/api/videos/sync')
def video_sync():
    new, updated = sync_videos_to_db()
    return jsonify({'status': 'ok', 'new_items': new, 'updated_items': updated})


@app.route('/api/videos/save_dimensions', methods=['POST'])
def video_save_dimensions():
    data = request.json
    filename = data.get('filename', '')
    width = data.get('width', 0)
    height = data.get('height', 0)
    if filename and width and height:
        conn = get_video_db()
        cursor = conn.cursor()
        cursor.execute('UPDATE videos SET video_width = ?, video_height = ?, updated_at = CURRENT_TIMESTAMP WHERE filename = ?', (width, height, filename))
        conn.commit()
        conn.close()
        return jsonify({'status': 'ok'})
    return jsonify({'status': 'error'})


@app.route('/api/videos/save_thumbnail', methods=['POST'])
def video_save_thumbnail():
    data = request.json
    video_name = data.get('item_name', '')
    thumbnail_data = data.get('thumbnail', '')
    video_width = data.get('width', 0)
    video_height = data.get('height', 0)
    source = data.get('source', 'local')

    if not video_name or not thumbnail_data:
        return jsonify({'status': 'error', 'message': 'Missing item_name or thumbnail'})

    resized_data = resize_thumbnail(thumbnail_data)
    if not resized_data:
        return jsonify({'status': 'error', 'message': 'Failed to resize thumbnail'})

    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT folder, full_path FROM videos WHERE filename = ? AND source = ?',
        (video_name, source)
    )
    row = cursor.fetchone()

    if row and row['folder']:
        thumbnail_rel = f"{row['folder']}/{os.path.splitext(video_name)[0]}.jpg"
    else:
        thumbnail_rel = f"{os.path.splitext(video_name)[0]}.jpg"

    if source == 'genesys':
        if not GENESYS_AVAILABLE:
            conn.close()
            return jsonify({'status': 'error', 'message': 'Genesys Server not available'})
        thumb_dir = GENESYS_THUMBNAILS_DIR
    else:
        thumb_dir = THUMBNAILS_DIR

    thumbnail_path = os.path.join(thumb_dir, thumbnail_rel)
    os.makedirs(os.path.dirname(thumbnail_path), exist_ok=True)

    try:
        with open(thumbnail_path, 'wb') as f:
            f.write(base64.b64decode(resized_data))

        cursor.execute('''
            UPDATE videos 
            SET has_thumbnail = 1, thumbnail_path = ?, 
                video_width = ?, video_height = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE filename = ? AND source = ?
        ''', (thumbnail_rel, video_width, video_height, video_name, source))
        conn.commit()
        conn.close()

        if source == 'genesys' and row:
            rel_path = f"{row['folder']}/{video_name}" if row['folder'] else video_name
            register_video_in_json(
                rel_path,
                row['full_path'] if 'full_path' in row.keys() else '',
                0, 0,
                width=video_width,
                height=video_height,
                thumbnail_rel=thumbnail_rel,
                source='genesys'
            )

        print(f"✅ Thumbnail saved: {thumbnail_path} ({video_width}x{video_height}) [{source}]")
        return jsonify({'status': 'ok', 'thumbnail_path': thumbnail_rel})
    except Exception as e:
        conn.close()
        print(f"❌ Error saving thumbnail: {e}")
        return jsonify({'status': 'error', 'message': str(e)})


# ===== Picture Routes =====
@app.route('/api/pictures')
def api_pictures():
    try:
        # ⭐ OPTIMIZED: sync حذف شد - فقط در startup یا endpoint دستی
        search = request.args.get('search', '').lower()
        category = request.args.get('category', '')
        star = request.args.get('star', '')
        age_group = request.args.get('age_group', '')
        subcategory = request.args.get('subcategory', '')
        category_type = request.args.get('category_type', '')
        category_subtype = request.args.get('category_subtype', '')
        category_sub_subtype = request.args.get('category_sub_subtype', '')

        pictures = get_filtered_pictures(search, category, star, age_group, subcategory,
                                         category_type, category_subtype, category_sub_subtype)

        response = {'items': pictures, 'total': len(pictures)}
        response.update(build_picture_filter_metadata())
        return jsonify(response)
    except Exception as e:
        print(f"❌ Error in /api/pictures: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/pictures/missing-thumbnails')
def picture_missing_thumbnails():
    pictures = get_pictures_without_thumbnails()
    return jsonify({'items': pictures, 'count': len(pictures)})


@app.route('/api/pictures/sync')
def picture_sync():
    new, updated = sync_pictures_to_db()
    return jsonify({'status': 'ok', 'new_items': new, 'updated_items': updated})


@app.route('/api/pictures/save_dimensions', methods=['POST'])
def picture_save_dimensions():
    data = request.json
    filename = data.get('filename', '')
    width = data.get('width', 0)
    height = data.get('height', 0)
    if filename and width and height:
        update_picture_dimensions(filename, width, height)
        return jsonify({'status': 'ok'})
    return jsonify({'status': 'error'})


@app.route('/api/pictures/save_thumbnail', methods=['POST'])
def picture_save_thumbnail():
    data = request.json
    picture_name = data.get('item_name', '')
    thumbnail_data = data.get('thumbnail', '')
    img_width = data.get('width', 0)
    img_height = data.get('height', 0)
    source = data.get('source', 'local')

    if not picture_name or not thumbnail_data:
        return jsonify({'status': 'error'})

    resized_data = resize_thumbnail(thumbnail_data)
    if not resized_data:
        return jsonify({'status': 'error'})

    thumbnail_rel = f"{os.path.splitext(picture_name)[0]}.jpg"

    if source == 'genesys':
        if not GENESYS_AVAILABLE:
            return jsonify({'status': 'error', 'message': 'Genesys Server not available'})
        thumb_dir = GENESYS_PICTURES_THUMBNAILS_DIR
    else:
        thumb_dir = PICTURES_THUMBNAILS_DIR

    thumbnail_path = os.path.join(thumb_dir, thumbnail_rel)
    os.makedirs(os.path.dirname(thumbnail_path), exist_ok=True)

    try:
        with open(thumbnail_path, 'wb') as f:
            f.write(base64.b64decode(resized_data))

        conn = get_picture_db()
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE pictures 
            SET has_thumbnail = 1, thumbnail_path = ?, 
                image_width = ?, image_height = ?
            WHERE filename = ? AND source = ?
        ''', (thumbnail_rel, img_width, img_height, picture_name, source))
        conn.commit()
        conn.close()

        return jsonify({'status': 'ok'})
    except Exception as e:
        print(f"Error: {e}")
        return jsonify({'status': 'error'})


# ===== File Serving =====
@app.route('/videos/<path:filename>')
def serve_video(filename):
    if filename.startswith('genesys/'):
        real_path = filename[len('genesys/'):]
        if not GENESYS_AVAILABLE:
            return jsonify({'error': 'Genesys Server not available'}), 404
        return send_from_directory(GENESYS_VIDEOS_DIR, real_path)
    return send_from_directory(VIDEOS_DIR, filename)


@app.route('/thumbnails/<path:filename>')
def serve_video_thumbnail(filename):
    if filename.startswith('genesys/'):
        real_path = filename[len('genesys/'):]
        if not GENESYS_AVAILABLE:
            return '', 404
        return send_from_directory(GENESYS_THUMBNAILS_DIR, real_path)
    return send_from_directory(THUMBNAILS_DIR, filename)


@app.route('/pictures/<path:filename>')
def serve_picture(filename):
    if filename.startswith('genesys/'):
        real_path = filename[len('genesys/'):]
        if not GENESYS_AVAILABLE:
            return '', 404
        return send_from_directory(GENESYS_PICTURES_DIR, real_path)
    return send_from_directory(PICTURES_DIR, filename)


@app.route('/pictures_thumbnails/<path:filename>')
def serve_picture_thumbnail(filename):
    if filename.startswith('genesys/'):
        real_path = filename[len('genesys/'):]
        if not GENESYS_AVAILABLE:
            return '', 404
        return send_from_directory(GENESYS_PICTURES_THUMBNAILS_DIR, real_path)
    return send_from_directory(PICTURES_THUMBNAILS_DIR, filename)


# ===== Star Avatars =====
# ⭐ OPTIMIZED: cache برای avatar paths
_star_avatar_cache = {}
_star_avatar_lock = threading.Lock()


def find_star_avatar(star_name):
    """⭐ یافتن avatar با cache"""
    with _star_avatar_lock:
        if star_name in _star_avatar_cache:
            return _star_avatar_cache[star_name]

    search_dirs = [VIDEOS_DIR, PICTURES_DIR]
    if GENESYS_AVAILABLE:
        search_dirs.extend([GENESYS_VIDEOS_DIR, GENESYS_PICTURES_DIR])

    avatar_files = ['star.jpg', 'star.png', 'profile.jpg', 'profile.png', 'avatar.jpg', 'avatar.png']
    result = None

    for search_dir in search_dirs:
        if not os.path.exists(search_dir):
            continue
        try:
            for root, dirs, files in os.walk(search_dir):
                if os.path.basename(root) == star_name:
                    for file in files:
                        if file.lower() in avatar_files:
                            result = os.path.join(root, file)
                            break
                    if result:
                        break
        except Exception:
            continue
        if result:
            break

    with _star_avatar_lock:
        _star_avatar_cache[star_name] = result
    return result


@app.route('/star_avatars/<path:filename>')
def serve_star_avatar(filename):
    star_name = os.path.splitext(filename)[0]
    avatar_path = find_star_avatar(star_name)

    if avatar_path:
        return send_from_directory(os.path.dirname(avatar_path), os.path.basename(avatar_path))
    return '', 404


# ===== Delete Routes =====
@app.route('/api/delete_item/<int:item_id>', methods=['DELETE'])
def delete_item_route(item_id):
    try:
        media_type = request.args.get('media_type', '')

        if media_type == 'videos':
            return delete_video_by_id(item_id)
        elif media_type == 'pictures':
            return delete_picture_by_id(item_id)

        conn = get_video_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM videos WHERE id = ?', (item_id,))
        video = cursor.fetchone()
        conn.close()
        if video:
            return delete_video_by_id(item_id)

        conn = get_picture_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM pictures WHERE id = ?', (item_id,))
        picture = cursor.fetchone()
        conn.close()
        if picture:
            return delete_picture_by_id(item_id)

        return jsonify({'status': 'error', 'message': 'Item not found'}), 404
    except Exception as e:
        print(f"❌ Error deleting item: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


def delete_video_by_id(video_id):
    try:
        conn = get_video_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM videos WHERE id = ?', (video_id,))
        video = cursor.fetchone()
        if not video:
            conn.close()
            return jsonify({'status': 'error', 'message': 'Video not found'}), 404

        source = video['source'] if 'source' in video.keys() else 'local'

        cursor.execute('DELETE FROM video_tags WHERE video_id = ?', (video_id,))
        cursor.execute('DELETE FROM videos WHERE id = ?', (video_id,))
        conn.commit()
        conn.close()

        video_path = video['full_path']
        if os.path.exists(video_path):
            os.remove(video_path)
            print(f"🗑️ Deleted video: {video_path}")

        if video['thumbnail_path']:
            thumb_base = GENESYS_THUMBNAILS_DIR if source == 'genesys' else THUMBNAILS_DIR
            thumb_path = os.path.join(thumb_base, video['thumbnail_path'])
            if os.path.exists(thumb_path):
                os.remove(thumb_path)

        if source == 'genesys':
            rel = f"{video['folder']}/{video['filename']}" if video['folder'] else video['filename']
            remove_video_from_json(rel)

        return jsonify({'status': 'ok', 'message': f'Deleted video: {video["filename"]}'})
    except Exception as e:
        print(f"❌ Error deleting video: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


def delete_picture_by_id(picture_id):
    try:
        conn = get_picture_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM pictures WHERE id = ?', (picture_id,))
        picture = cursor.fetchone()
        if not picture:
            conn.close()
            return jsonify({'status': 'error', 'message': 'Picture not found'}), 404

        source = picture['source'] if 'source' in picture.keys() else 'local'

        cursor.execute('DELETE FROM pictures WHERE id = ?', (picture_id,))
        conn.commit()
        conn.close()

        picture_path = picture['full_path']
        if os.path.exists(picture_path):
            os.remove(picture_path)
            print(f"🗑️ Deleted picture: {picture_path}")

        if picture['thumbnail_path']:
            thumb_base = GENESYS_PICTURES_THUMBNAILS_DIR if source == 'genesys' else PICTURES_THUMBNAILS_DIR
            thumb_path = os.path.join(thumb_base, picture['thumbnail_path'])
            if os.path.exists(thumb_path):
                os.remove(thumb_path)

        return jsonify({'status': 'ok', 'message': f'Deleted picture: {picture["filename"]}'})
    except Exception as e:
        print(f"❌ Error deleting picture: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ===== Transfer Routes =====
@app.route('/api/get_folder_structure/<media_type>')
def get_folder_structure(media_type):
    try:
        base_dir = VIDEOS_DIR if media_type == 'videos' else PICTURES_DIR

        def scan_dirs(path, relative=''):
            structure = []
            if not os.path.exists(path):
                return structure
            for item in sorted(os.listdir(path)):
                item_path = os.path.join(path, item)
                if os.path.isdir(item_path) and item not in ['thumbnails', '__pycache__', '.git']:
                    rel_path = os.path.join(relative, item).replace(os.sep, '/') if relative else item
                    structure.append({
                        'name': item,
                        'path': rel_path,
                        'children': scan_dirs(item_path, rel_path)
                    })
            return structure

        structure = scan_dirs(base_dir)
        return jsonify({'status': 'ok', 'folders': structure})
    except Exception as e:
        print(f"❌ Error getting folder structure: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/api/transfer_item/<int:item_id>', methods=['POST'])
def transfer_item(item_id):
    try:
        data = request.json
        target_folder = data.get('target_folder', '')
        media_type = data.get('media_type', '')

        if media_type == 'videos':
            return transfer_video(item_id, target_folder)
        elif media_type == 'pictures':
            return transfer_picture(item_id, target_folder)

        conn = get_video_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM videos WHERE id = ?', (item_id,))
        video = cursor.fetchone()
        conn.close()
        if video:
            return transfer_video(item_id, target_folder)

        conn = get_picture_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM pictures WHERE id = ?', (item_id,))
        picture = cursor.fetchone()
        conn.close()
        if picture:
            return transfer_picture(item_id, target_folder)

        return jsonify({'status': 'error', 'message': 'Item not found'}), 404
    except Exception as e:
        print(f"❌ Error transferring item: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


def transfer_video(video_id, target_folder):
    try:
        conn = get_video_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM videos WHERE id = ?', (video_id,))
        video = cursor.fetchone()
        if not video:
            conn.close()
            return jsonify({'status': 'error', 'message': 'Video not found'}), 404

        source = video['source'] if 'source' in video.keys() else 'local'
        videos_root = GENESYS_VIDEOS_DIR if source == 'genesys' else VIDEOS_DIR
        thumbs_root = GENESYS_THUMBNAILS_DIR if source == 'genesys' else THUMBNAILS_DIR

        old_path = video['full_path']
        filename = video['filename']

        new_dir = os.path.join(videos_root, target_folder) if target_folder else videos_root
        new_path = os.path.join(new_dir, filename)
        os.makedirs(new_dir, exist_ok=True)

        if os.path.exists(new_path):
            conn.close()
            return jsonify({'status': 'error', 'message': f'File already exists: {filename}'}), 400

        shutil.move(old_path, new_path)

        if video['thumbnail_path']:
            old_thumb = os.path.join(thumbs_root, video['thumbnail_path'])
            if os.path.exists(old_thumb):
                thumb_rel = os.path.splitext(os.path.join(target_folder, filename))[0] + '.jpg' if target_folder else os.path.splitext(filename)[0] + '.jpg'
                new_thumb = os.path.join(thumbs_root, thumb_rel)
                os.makedirs(os.path.dirname(new_thumb), exist_ok=True)
                shutil.move(old_thumb, new_thumb)

        conn.commit()
        conn.close()

        if source == 'genesys':
            old_rel = f"{video['folder']}/{filename}" if video['folder'] else filename
            remove_video_from_json(old_rel)

        sync_videos_to_db()
        return jsonify({'status': 'ok', 'message': f'Transferred to: {target_folder or "root"}'})
    except Exception as e:
        print(f"❌ Error transferring video: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


def transfer_picture(picture_id, target_folder):
    try:
        conn = get_picture_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM pictures WHERE id = ?', (picture_id,))
        picture = cursor.fetchone()
        if not picture:
            conn.close()
            return jsonify({'status': 'error', 'message': 'Picture not found'}), 404

        source = picture['source'] if 'source' in picture.keys() else 'local'
        pics_root = GENESYS_PICTURES_DIR if source == 'genesys' else PICTURES_DIR
        thumbs_root = GENESYS_PICTURES_THUMBNAILS_DIR if source == 'genesys' else PICTURES_THUMBNAILS_DIR

        old_path = picture['full_path']
        filename = picture['filename']

        new_dir = os.path.join(pics_root, target_folder) if target_folder else pics_root
        new_path = os.path.join(new_dir, filename)
        os.makedirs(new_dir, exist_ok=True)

        if os.path.exists(new_path):
            conn.close()
            return jsonify({'status': 'error', 'message': f'File already exists: {filename}'}), 400

        shutil.move(old_path, new_path)

        if picture['thumbnail_path']:
            old_thumb = os.path.join(thumbs_root, picture['thumbnail_path'])
            if os.path.exists(old_thumb):
                thumb_rel = os.path.splitext(os.path.join(target_folder, filename))[0] + '.jpg' if target_folder else os.path.splitext(filename)[0] + '.jpg'
                new_thumb = os.path.join(thumbs_root, thumb_rel)
                os.makedirs(os.path.dirname(new_thumb), exist_ok=True)
                shutil.move(old_thumb, new_thumb)

        conn.commit()
        conn.close()

        sync_pictures_to_db()
        return jsonify({'status': 'ok', 'message': f'Transferred to: {target_folder or "root"}'})
    except Exception as e:
        print(f"❌ Error transferring picture: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ===== Duplicates =====
@app.route('/api/duplicates')
def get_duplicates():
    try:
        conn = get_video_db()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT v.*, GROUP_CONCAT(vt.tag) as tags_str
            FROM videos v
            LEFT JOIN video_tags vt ON v.id = vt.video_id
            GROUP BY v.id
            ORDER BY v.size, v.video_width, v.video_height
        ''')

        all_videos = []
        for row in cursor.fetchall():
            video = dict(row)
            video['tags'] = video['tags_str'].split(',') if video['tags_str'] else []
            if 'tags_str' in video:
                del video['tags_str']

            source = video.get('source', 'local') or 'local'
            folder_prefix = f"{row['folder']}/" if row['folder'] else ''

            if source == 'genesys':
                video['video_url'] = f"/videos/genesys/{folder_prefix}{row['filename']}"
                video['thumbnail'] = f"/thumbnails/genesys/{row['thumbnail_path']}" if row['has_thumbnail'] and row['thumbnail_path'] else None
            else:
                video['video_url'] = f"/videos/{folder_prefix}{row['filename']}"
                video['thumbnail'] = f"/thumbnails/{row['thumbnail_path']}" if row['has_thumbnail'] and row['thumbnail_path'] else None

            all_videos.append(video)

        conn.close()

        duplicate_groups = group_duplicate_videos(all_videos)
        total_duplicates = sum(len(group['items']) - 1 for group in duplicate_groups)

        return jsonify({
            'duplicates': duplicate_groups,
            'total_duplicates': total_duplicates
        })
    except Exception as e:
        print(f"❌ Error getting duplicates: {e}")
        return jsonify({'error': str(e)}), 500


def group_duplicate_videos(videos):
    groups = []
    seen_ids = set()
    for video in videos:
        if video['id'] in seen_ids:
            continue
        similar = [video]
        seen_ids.add(video['id'])
        for other in videos:
            if other['id'] in seen_ids or other['id'] == video['id']:
                continue
            if are_videos_duplicate(video, other):
                similar.append(other)
                seen_ids.add(other['id'])
        if len(similar) > 1:
            groups.append({'items': similar, 'count': len(similar)})
    return groups


def are_videos_duplicate(video1, video2):
    if not video1.get('size') or not video2.get('size'):
        return False
    if video1['size'] != video2['size']:
        return False
    if video1.get('video_width') and video2.get('video_width'):
        if video1['video_width'] != video2['video_width']:
            return False
        if video1.get('video_height') and video2.get('video_height'):
            if video1['video_height'] != video2['video_height']:
                return False
    return True


def detect_duplicates(items):
    duplicates = {}
    for item in items:
        key_parts = []
        if 'size' in item:
            key_parts.append(f"size:{item['size']}")
        if item.get('video_width'):
            key_parts.append(f"width:{item['video_width']}")
        if item.get('video_height'):
            key_parts.append(f"height:{item['video_height']}")
        if item.get('duration'):
            key_parts.append(f"duration:{item['duration']}")
        if item.get('fps'):
            key_parts.append(f"fps:{item['fps']}")
        if len(key_parts) >= 3:
            key = '|'.join(key_parts)
            if key not in duplicates:
                duplicates[key] = []
            duplicates[key].append(item)

    for key, dup_items in duplicates.items():
        if len(dup_items) > 1:
            for i, dup_item in enumerate(dup_items):
                if i > 0:
                    for item in items:
                        if item.get('id') == dup_item['id']:
                            item['is_duplicate'] = True
                            item['duplicate_info'] = f"Same as: {dup_items[0]['filename']}"
                            break
    return items


# ============== Database.json Endpoints ==============
@app.route('/api/database-json/status')
def database_json_status():
    if not GENESYS_AVAILABLE:
        return jsonify({'error': 'Genesys Server not available'}), 503

    data = load_database_json()
    total = len(data.get('videos', {}))
    with_thumb = sum(
        1 for v in data['videos'].values()
        if v.get('thumbnail') and os.path.exists(v['thumbnail'].get('full_path', ''))
    )

    return jsonify({
        'path': GENESYS_DATABASE_JSON,
        'exists': os.path.exists(GENESYS_DATABASE_JSON),
        'total_videos': total,
        'with_thumbnail': with_thumb,
        'without_thumbnail': total - with_thumb,
    })


@app.route('/api/database-json/cleanup', methods=['POST'])
def database_json_cleanup():
    if not GENESYS_AVAILABLE:
        return jsonify({'error': 'Genesys Server not available'}), 503

    removed = cleanup_database_json()
    return jsonify({'status': 'ok', 'removed': removed})

@app.route('/api/videos/fix_regions')
def fix_regions():
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE videos SET region = 'usa' WHERE region IS NULL OR region = ''")
    conn.commit()
    count = cursor.rowcount
    conn.close()
    return jsonify({'status': 'ok', 'updated': count})

@app.route('/debug')
def debug():
    conn = get_video_db()
    cursor = conn.cursor()
    cursor.execute("SELECT source, COUNT(*) as count FROM videos GROUP BY source")
    video_sources = {row['source']: row['count'] for row in cursor.fetchall()}
    conn.close()

    conn = get_picture_db()
    cursor = conn.cursor()
    cursor.execute("SELECT source, COUNT(*) as count FROM pictures GROUP BY source")
    picture_sources = {row['source']: row['count'] for row in cursor.fetchall()}
    conn.close()

    return jsonify({
        'videos_dir': VIDEOS_DIR,
        'genesys_videos_dir': GENESYS_VIDEOS_DIR,
        'genesys_thumbnails_dir': GENESYS_THUMBNAILS_DIR,
        'genesys_database_json': GENESYS_DATABASE_JSON,
        'pictures_dir': PICTURES_DIR,
        'genesys_pictures_dir': GENESYS_PICTURES_DIR,
        'genesys_available': GENESYS_AVAILABLE,
        'video_sources': video_sources,
        'picture_sources': picture_sources,
    })


# ============== Genesys Panel Routes ==============
@app.route('/Main.html')
def main():
    return render_template('Main.html')


@app.route('/Sidebar.html')
def sidebar():
    media_type = request.args.get('media_type', 'videos')
    return render_template('Sidebar.html', media_type=media_type)

@app.route('/Backbar.html')
def Backbar():
    return render_template('Backbar.html')


@app.route('/Footer.html')
def footer():
    return render_template('Footer.html')


if __name__ == '__main__':
    init_video_db()
    init_picture_db()

    print("📁 Syncing videos...")
    sync_videos_to_db()

    print("📁 Syncing pictures...")
    sync_pictures_to_db()

    print("=" * 60)
    print("🚀 Server running on http://127.0.0.1:5010")
    print("=" * 60)

    app.run(host='127.0.0.1', port=5010, debug=True)