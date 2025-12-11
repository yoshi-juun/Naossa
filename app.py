
import io
import csv
import os
import sqlite3
from datetime import datetime
import pytz
from urllib.parse import quote
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, make_response
from werkzeug.utils import secure_filename

# --- Flask App Initialization ---
app = Flask(__name__)
app.secret_key = 'your_very_secret_key_for_session_management' # Replace with a real secret key in production
DB_FILE = 'db.sqlite3'
JST = pytz.timezone('Asia/Tokyo')
IMAGE_UPLOAD_REL_PATH = os.path.join('static', 'images')
IMAGE_UPLOAD_ABS_PATH = os.path.join(app.root_path, 'static', 'images')
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'svg', 'webp'}

# --- Database Helper ---
def get_db_connection():
    """Establishes a connection to the SQLite database."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def get_stimulus_set(conn, set_id):
    """Fetches a single stimulus set row."""
    return conn.execute(
        'SELECT id, name, description FROM stimulus_sets WHERE id = ?',
        (set_id,)
    ).fetchone()

def allowed_image_file(filename: str) -> bool:
    """Checks whether the uploaded filename has an allowed image extension."""
    return (
        bool(filename)
        and '.' in filename
        and filename.rsplit('.', 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS
    )

# --- Routes ---
@app.route('/')
def menu():
    """Displays the main menu."""
    return render_template('menu.html')

@app.route('/register')
def register():
    """Displays the stimulus set selection page."""
    session.pop('participant_id', None)
    session.pop('participant_name', None)
    session.pop('stimulus_set_id', None)
    session.pop('stimulus_set_name', None)
    conn = get_db_connection()
    stimulus_sets = conn.execute(
        """
        SELECT 
            ss.id,
            ss.name,
            ss.description,
            ss.created_at,
            COUNT(si.id) AS item_count
        FROM stimulus_sets ss
        LEFT JOIN stimulus_set_items si ON si.stimulus_set_id = ss.id
        GROUP BY ss.id
        ORDER BY ss.created_at DESC
        """
    ).fetchall()
    conn.close()
    return render_template('select_set.html', stimulus_sets=stimulus_sets)

@app.route('/register/<int:set_id>')
def register_for_set(set_id):
    """Displays the participant registration page for a specific set."""
    conn = get_db_connection()
    stimulus_set = get_stimulus_set(conn, set_id)
    if not stimulus_set:
        conn.close()
        return "Stimulus set not found", 404
    
    item_count_row = conn.execute(
        'SELECT COUNT(*) AS count FROM stimulus_set_items WHERE stimulus_set_id = ?',
        (set_id,)
    ).fetchone()
    conn.close()
    
    item_count = item_count_row['count'] if item_count_row else 0
    if item_count == 0:
        return "Stimulus set has no problems. Please configure it before starting an experiment.", 400
    
    return render_template('index.html', stimulus_set=stimulus_set, item_count=item_count)
    
@app.route('/admin')
def admin_dashboard():
    """Top-level admin dashboard with navigation buttons."""
    conn = get_db_connection()
    stats = {
        'participants': conn.execute('SELECT COUNT(*) AS c FROM participants').fetchone()['c'],
        'stimuli': conn.execute('SELECT COUNT(*) AS c FROM stimuli').fetchone()['c'],
        'stimulus_sets': conn.execute('SELECT COUNT(*) AS c FROM stimulus_sets').fetchone()['c'],
    }
    conn.close()
    return render_template('admin.html', stats=stats)

@app.route('/admin/data')
def admin_data():
    """Displays the administrator view with all results."""
    conn = get_db_connection()
    
    participants = conn.execute(
        """
        SELECT 
            p.id, 
            p.name, 
            p.created_at,
            ss.name AS set_name
        FROM participants p
        JOIN stimulus_sets ss ON ss.id = p.stimulus_set_id
        ORDER BY p.created_at DESC
        """
    ).fetchall()
    
    trials = conn.execute(
        """
        SELECT 
            t.participant_id,
            t.trial_index,
            s.text_en,
            t.t1_started_at,
            t.t2_first_voice_at,
            t.t3_finished_at,
            t.duration_total_sec,
            t.duration_thinking_sec,
            t.duration_speaking_sec,
            t.created_at as trial_created_at
        FROM trials t
        JOIN stimuli s ON t.stimulus_id = s.id
        ORDER BY t.participant_id, t.trial_index
        """
    ).fetchall()
    
    results = {
        p['id']: {
            'name': p['name'],
            'created_at': p['created_at'],
            'set_name': p['set_name'],
            'trials': []
        } for p in participants
    }
    for trial in trials:
        if trial['participant_id'] in results:
            results[trial['participant_id']]['trials'].append(trial)

    conn.close()
    
    return render_template('admin_data.html', results=results)

@app.route('/admin/stimuli', methods=['GET', 'POST'])
def manage_stimuli():
    """Allows admins to create new stimuli entries."""
    conn = get_db_connection()
    error = None
    if request.method == 'POST':
        text_en = (request.form.get('text_en') or '').strip()
        uploaded_file = request.files.get('image_file')
        
        if not text_en:
            error = "英文は必須です。"
        elif not uploaded_file or uploaded_file.filename == '':
            error = "画像ファイルを選択してください。"
        elif not allowed_image_file(uploaded_file.filename):
            error = "対応していない画像形式です。（png / jpg / jpeg / gif / svg / webp）"
        else:
            filename = secure_filename(uploaded_file.filename)
            name, ext = os.path.splitext(filename)
            timestamp = datetime.now(JST).strftime('%Y%m%d%H%M%S%f')
            safe_filename = f"{name}_{timestamp}{ext}"
            os.makedirs(IMAGE_UPLOAD_ABS_PATH, exist_ok=True)
            save_path = os.path.join(IMAGE_UPLOAD_ABS_PATH, safe_filename)
            uploaded_file.save(save_path)
            image_path = os.path.join(IMAGE_UPLOAD_REL_PATH, safe_filename).replace(os.sep, '/')
            
            max_index_row = conn.execute('SELECT COALESCE(MAX(order_index), 0) AS max_idx FROM stimuli').fetchone()
            next_index = (max_index_row['max_idx'] or 0) + 1
            conn.execute(
                'INSERT INTO stimuli (image_path, text_en, order_index) VALUES (?, ?, ?)',
                (image_path, text_en, next_index)
            )
            conn.commit()
            conn.close()
            return redirect(url_for('manage_stimuli'))
    
    stimuli = conn.execute('SELECT id, image_path, text_en FROM stimuli ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('admin_stimuli.html', stimuli=stimuli, error=error)

@app.route('/admin/stimuli/<int:stimulus_id>/delete', methods=['POST'])
def delete_stimulus(stimulus_id):
    """Deletes a single stimulus and detaches it from sets."""
    conn = get_db_connection()
    try:
        conn.execute('DELETE FROM stimulus_set_items WHERE stimulus_id = ?', (stimulus_id,))
        conn.execute('DELETE FROM stimuli WHERE id = ?', (stimulus_id,))
        conn.commit()
    finally:
        conn.close()
    return redirect(url_for('manage_stimuli'))

@app.route('/admin/stimulus-sets', methods=['GET', 'POST'])
def manage_stimulus_sets():
    """Allows admins to assemble stimuli into ordered sets."""
    conn = get_db_connection()
    error = None
    
    if request.method == 'POST':
        set_name = (request.form.get('set_name') or '').strip()
        description = (request.form.get('description') or '').strip()
        sequence_raw = (request.form.get('stimulus_sequence') or '').strip()
        
        if not set_name:
            error = "セット名を入力してください。"
        elif not sequence_raw:
            error = "問題IDの順序を入力してください。"
        else:
            try:
                sequence = [int(s.strip()) for s in sequence_raw.split(',') if s.strip()]
            except ValueError:
                sequence = []
            if not sequence:
                error = "問題IDはカンマ区切りの整数で入力してください。"
            else:
                unique_ids = sorted(set(sequence))
                placeholders = ','.join('?' for _ in unique_ids)
                existing_rows = conn.execute(
                    f'SELECT id FROM stimuli WHERE id IN ({placeholders})',
                    unique_ids
                ).fetchall()
                existing_ids = {row['id'] for row in existing_rows}
                missing_ids = [sid for sid in unique_ids if sid not in existing_ids]
                if missing_ids:
                    error = "存在しない問題IDが含まれています。"
                else:
                    created_at = datetime.now(JST).isoformat()
                    cursor = conn.execute(
                        'INSERT INTO stimulus_sets (name, description, created_at) VALUES (?, ?, ?)',
                        (set_name, description, created_at)
                    )
                    set_id = cursor.lastrowid
                    for position, stimulus_id in enumerate(sequence, start=1):
                        conn.execute(
                            'INSERT INTO stimulus_set_items (stimulus_set_id, stimulus_id, position) VALUES (?, ?, ?)',
                            (set_id, stimulus_id, position)
                        )
                    conn.commit()
                    conn.close()
                    return redirect(url_for('manage_stimulus_sets'))
    
    stimulus_sets = conn.execute(
        """
        SELECT 
            ss.id,
            ss.name,
            ss.description,
            ss.created_at,
            COUNT(si.id) AS item_count
        FROM stimulus_sets ss
        LEFT JOIN stimulus_set_items si ON si.stimulus_set_id = ss.id
        GROUP BY ss.id
        ORDER BY ss.created_at DESC
        """
    ).fetchall()
    stimuli = conn.execute('SELECT id, text_en FROM stimuli ORDER BY id').fetchall()
    
    set_items = conn.execute(
        """
        SELECT 
            si.stimulus_set_id,
            si.position,
            s.text_en
        FROM stimulus_set_items si
        JOIN stimuli s ON s.id = si.stimulus_id
        ORDER BY si.stimulus_set_id, si.position
        """
    ).fetchall()
    conn.close()
    
    items_by_set = {}
    for item in set_items:
        items_by_set.setdefault(item['stimulus_set_id'], []).append(item)
    
    return render_template(
        'admin_stimulus_sets.html',
        stimulus_sets=stimulus_sets,
        stimuli=stimuli,
        items_by_set=items_by_set,
        error=error
    )

@app.route('/admin/stimulus-sets/<int:set_id>/delete', methods=['POST'])
def delete_stimulus_set(set_id):
    """Deletes a stimulus set along with related participants, trials, and items."""
    conn = get_db_connection()
    try:
        participant_rows = conn.execute(
            'SELECT id FROM participants WHERE stimulus_set_id = ?',
            (set_id,)
        ).fetchall()
        participant_ids = [row['id'] for row in participant_rows]

        if participant_ids:
            placeholders = ','.join('?' for _ in participant_ids)
            conn.execute(
                f'DELETE FROM trials WHERE participant_id IN ({placeholders})',
                participant_ids
            )
            conn.execute(
                f'DELETE FROM participants WHERE id IN ({placeholders})',
                participant_ids
            )

        conn.execute('DELETE FROM stimulus_set_items WHERE stimulus_set_id = ?', (set_id,))
        conn.execute('DELETE FROM stimulus_sets WHERE id = ?', (set_id,))
        conn.commit()
    finally:
        conn.close()

    return redirect(url_for('manage_stimulus_sets'))

@app.route('/start', methods=['POST'])
def start_experiment():
    """Registers a new participant session and starts the experiment."""
    participant_name = request.form.get('name')
    set_id = request.form.get('stimulus_set_id')
    if not participant_name or not set_id:
        return redirect(url_for('register'))

    try:
        set_id_int = int(set_id)
    except ValueError:
        return "Invalid stimulus set selected.", 400

    conn = get_db_connection()
    try:
        stimulus_set = get_stimulus_set(conn, set_id_int)
        if not stimulus_set:
            return "Stimulus set not found.", 404

        item_count = conn.execute(
            'SELECT COUNT(*) AS count FROM stimulus_set_items WHERE stimulus_set_id = ?',
            (set_id_int,)
        ).fetchone()['count']
        if item_count == 0:
            return "選択した問題セットには問題が設定されていません。", 400

        created_at_jst = datetime.now(JST).isoformat()
        cursor = conn.execute(
            'INSERT INTO participants (name, stimulus_set_id, created_at) VALUES (?, ?, ?)',
            (participant_name, set_id_int, created_at_jst)
        )
        participant_id = cursor.lastrowid
        conn.commit()
        
        session['participant_id'] = participant_id
        session['participant_name'] = participant_name
        session['stimulus_set_id'] = set_id_int
        session['stimulus_set_name'] = stimulus_set['name']
        
    except Exception as e:
        return f"An error occurred: {e}", 500
    finally:
        conn.close()

    return redirect(url_for('experiment'))

@app.route('/experiment')
def experiment():
    """Displays the experiment page."""
    if 'participant_id' not in session or 'stimulus_set_id' not in session:
        return redirect(url_for('register'))
    return render_template(
        'experiment.html',
        participant_name=session.get('participant_name'),
        stimulus_set_name=session.get('stimulus_set_name')
    )

@app.route('/api/stimuli')
def get_stimuli():
    """API endpoint to get all stimuli."""
    set_id = session.get('stimulus_set_id')
    if not set_id:
        return jsonify({'status': 'error', 'message': 'Stimulus set not selected'}), 400

    conn = get_db_connection()
    stimuli = conn.execute(
        """
        SELECT 
            s.id,
            s.image_path,
            s.text_en,
            si.position
        FROM stimulus_set_items si
        JOIN stimuli s ON s.id = si.stimulus_id
        WHERE si.stimulus_set_id = ?
        ORDER BY si.position
        """,
        (set_id,)
    ).fetchall()
    conn.close()
    return jsonify([dict(row) for row in stimuli])

@app.route('/api/trial/save', methods=['POST'])
def save_trial():
    """API endpoint to save a single trial result."""
    if 'participant_id' not in session:
        return jsonify({'status': 'error', 'message': 'Not authenticated'}), 401
    if 'stimulus_set_id' not in session:
        return jsonify({'status': 'error', 'message': 'Stimulus set not selected'}), 400
    
    data = request.json
    participant_id = session['participant_id']
    stimulus_set_id = session['stimulus_set_id']
    created_at_jst = datetime.now(JST).isoformat()
    
    conn = get_db_connection()
    conn.execute(
        """
        INSERT INTO trials (
            participant_id, stimulus_id, stimulus_set_id, trial_index, t1_started_at, 
            t2_first_voice_at, t3_finished_at, duration_total_sec, duration_thinking_sec, 
            duration_speaking_sec, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            participant_id,
            data.get('stimulus_id'),
            stimulus_set_id,
            data.get('trial_index'),
            data.get('t1_started_at'),
            data.get('t2_first_voice_at'),
            data.get('t3_finished_at'),
            data.get('duration_total_sec'),
            data.get('duration_thinking_sec'),
            data.get('duration_speaking_sec'),
            created_at_jst
        )
    )
    conn.commit()
    conn.close()
    
    return jsonify({'status': 'success'})

@app.route('/results')
def results():
    """Redirects to the results page of the current participant."""
    if 'participant_id' not in session:
        return redirect(url_for('register'))
    return redirect(url_for('show_results', participant_id=session['participant_id']))


@app.route('/results/<int:participant_id>')
def show_results(participant_id):
    """Displays the results for a specific participant."""
    conn = get_db_connection()
    participant = conn.execute(
        """
        SELECT 
            p.name,
            ss.name AS set_name
        FROM participants p
        JOIN stimulus_sets ss ON ss.id = p.stimulus_set_id
        WHERE p.id = ?
        """,
        (participant_id,)
    ).fetchone()
    if not participant:
        return "Participant not found", 404

    trials = conn.execute(
        """
        SELECT 
            t.trial_index,
            s.image_path,
            s.text_en,
            t.t1_started_at,
            t.t2_first_voice_at,
            t.t3_finished_at,
            t.duration_total_sec,
            t.duration_thinking_sec,
            t.duration_speaking_sec
        FROM trials t
        JOIN stimuli s ON t.stimulus_id = s.id
        WHERE t.participant_id = ?
        ORDER BY t.trial_index
        """,
        (participant_id,)
    ).fetchall()
    conn.close()
    
    return render_template(
        'results.html',
        trials=trials,
        participant=participant,
        participant_id=participant_id
    )

@app.route('/api/results/csv/<int:participant_id>')
def download_csv(participant_id):
    """Generates and downloads a CSV file with the results."""
    conn = get_db_connection()
    participant = conn.execute('SELECT name FROM participants WHERE id = ?', (participant_id,)).fetchone()
    if not participant:
        return "Participant not found", 404

    trials = conn.execute(
        """
        SELECT 
            t.trial_index,
            p.name as participant_name,
            ss.id as stimulus_set_id,
            ss.name as stimulus_set_name,
            s.id as stimulus_id,
            s.text_en,
            t.t1_started_at,
            t.t2_first_voice_at,
            t.t3_finished_at,
            t.duration_total_sec,
            t.duration_thinking_sec,
            t.duration_speaking_sec,
            t.created_at
        FROM trials t
        JOIN stimuli s ON t.stimulus_id = s.id
        JOIN participants p ON t.participant_id = p.id
        JOIN stimulus_sets ss ON ss.id = t.stimulus_set_id
        WHERE t.participant_id = ?
        ORDER BY t.trial_index
        """,
        (participant_id,)
    ).fetchall()
    conn.close()

    # Create CSV in memory
    si = io.StringIO()
    cw = csv.writer(si)
    
    # Header
    cw.writerow([
        'trial_index', 'participant_name', 'stimulus_set_id', 'stimulus_set_name',
        'stimulus_id', 'text_en', 
        't1_started_at', 't2_first_voice_at', 't3_finished_at', 
        'duration_total_sec', 'duration_thinking_sec', 'duration_speaking_sec', 'created_at'
    ])
    
    # Data
    cw.writerows(trials)
    
    output = make_response(si.getvalue().encode('utf-8-sig'))
    filename = f"results_{participant['name']}.csv"
    output.headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(filename)}"
    output.headers["Content-type"] = "text/csv; charset=utf-8"
    return output

@app.route('/api/results/csv/all')
def download_all_csv():
    """Generates and downloads a single CSV file with all results from all participants."""
    conn = get_db_connection()
    
    # Fetch all trials from all participants, ordered correctly
    all_trials = conn.execute(
        """
        SELECT 
            p.id as participant_id,
            p.name as participant_name,
            p.created_at as participant_created_at,
            ss.id as stimulus_set_id,
            ss.name as stimulus_set_name,
            t.trial_index,
            s.id as stimulus_id,
            s.text_en,
            t.t1_started_at,
            t.t2_first_voice_at,
            t.t3_finished_at,
            t.duration_total_sec,
            t.duration_thinking_sec,
            t.duration_speaking_sec,
            t.created_at as trial_created_at
        FROM trials t
        JOIN stimuli s ON t.stimulus_id = s.id
        JOIN participants p ON t.participant_id = p.id
        JOIN stimulus_sets ss ON ss.id = t.stimulus_set_id
        ORDER BY p.id, t.trial_index
        """
    ).fetchall()
    conn.close()

    # Create CSV in memory
    si = io.StringIO()
    cw = csv.writer(si)
    
    # Header
    cw.writerow([
        'participant_id', 'participant_name', 'participant_created_at',
        'stimulus_set_id', 'stimulus_set_name',
        'trial_index', 'stimulus_id', 'text_en', 
        't1_started_at', 't2_first_voice_at', 't3_finished_at', 
        'duration_total_sec', 'duration_thinking_sec', 'duration_speaking_sec', 
        'trial_created_at'
    ])
    
    # Data
    cw.writerows(all_trials)
    
    output = make_response(si.getvalue().encode('utf-8-sig'))
    datestamp = datetime.now(JST).strftime('%Y-%m-%d')
    filename = f"all_results_{datestamp}.csv"
    output.headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(filename)}"
    output.headers["Content-type"] = "text/csv; charset=utf-8"
    return output

@app.route('/delete_participant/<int:participant_id>', methods=['POST'])
def delete_participant(participant_id):
    """Deletes a participant and all their associated trials."""
    conn = get_db_connection()
    try:
        # Delete associated trials first
        conn.execute('DELETE FROM trials WHERE participant_id = ?', (participant_id,))
        
        # Delete the participant
        conn.execute('DELETE FROM participants WHERE id = ?', (participant_id,))
        
        conn.commit()
    finally:
        conn.close()
    
    return redirect(url_for('admin_data'))

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000)
