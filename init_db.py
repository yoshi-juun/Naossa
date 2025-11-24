
import sqlite3
import os
from datetime import datetime

# --- Configuration ---
DB_FILE = 'db.sqlite3'
IMAGE_DIR = os.path.join('static', 'images')

# --- Sample Data ---
# (image_file_name, text_en)
STIMULI_DATA = [
    ('image1.svg', 'A cat is sleeping on the sofa.'),
    ('image2.svg', 'A dog is playing with a ball in the park.'),
    ('image3.svg', 'She is reading a book in the library.'),
    ('image4.svg', 'They are watching a movie at the cinema.'),
    ('image5.svg', 'He is cooking dinner in the kitchen.'),
]

STIMULUS_SET_DEFINITIONS = [
    ('サンプルセットA', '標準の5問セット', [1, 2, 3, 4, 5]),
    ('ショートセットB', '短縮版（3問）', [1, 3, 5]),
]

def get_db_connection():
    """Establishes a connection to the SQLite database."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def create_tables(conn):
    """Creates the necessary tables if they don't exist."""
    cursor = conn.cursor()

    # Drop existing tables for a clean setup
    cursor.execute("DROP TABLE IF EXISTS stimulus_set_items")
    cursor.execute("DROP TABLE IF EXISTS trials")
    cursor.execute("DROP TABLE IF EXISTS participants")
    cursor.execute("DROP TABLE IF EXISTS stimulus_sets")
    cursor.execute("DROP TABLE IF EXISTS stimuli")

    # stimuli table
    cursor.execute("""
        CREATE TABLE stimuli (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image_path TEXT NOT NULL,
            text_en TEXT NOT NULL,
            order_index INTEGER NOT NULL
        )
    """)

    # stimulus sets table
    cursor.execute("""
        CREATE TABLE stimulus_sets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            created_at TEXT NOT NULL
        )
    """)

    # stimulus set items table
    cursor.execute("""
        CREATE TABLE stimulus_set_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stimulus_set_id INTEGER NOT NULL,
            stimulus_id INTEGER NOT NULL,
            position INTEGER NOT NULL,
            FOREIGN KEY (stimulus_set_id) REFERENCES stimulus_sets (id),
            FOREIGN KEY (stimulus_id) REFERENCES stimuli (id)
        )
    """)

    # participants table
    cursor.execute("""
        CREATE TABLE participants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            stimulus_set_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (stimulus_set_id) REFERENCES stimulus_sets (id)
        )
    """)

    # trials table
    cursor.execute("""
        CREATE TABLE trials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            participant_id INTEGER NOT NULL,
            stimulus_id INTEGER NOT NULL,
            stimulus_set_id INTEGER NOT NULL,
            trial_index INTEGER NOT NULL,
            t1_started_at TEXT,
            t2_first_voice_at TEXT,
            t3_finished_at TEXT,
            duration_total_sec REAL,
            duration_thinking_sec REAL,
            duration_speaking_sec REAL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (participant_id) REFERENCES participants (id),
            FOREIGN KEY (stimulus_id) REFERENCES stimuli (id),
            FOREIGN KEY (stimulus_set_id) REFERENCES stimulus_sets (id)
        )
    """)

    print("Tables created successfully.")
    conn.commit()

def insert_sample_data(conn):
    """Inserts sample stimuli data into the database."""
    cursor = conn.cursor()
    
    for i, (image_name, text) in enumerate(STIMULI_DATA):
        image_path = os.path.join(IMAGE_DIR, image_name).replace(os.sep, '/')
        cursor.execute(
            "INSERT INTO stimuli (image_path, text_en, order_index) VALUES (?, ?, ?)",
            (image_path, text, i + 1)
        )
    
    print(f"{len(STIMULI_DATA)} sample stimuli inserted.")
    conn.commit()

def insert_sample_sets(conn):
    """Creates sample stimulus sets using the predefined stimuli."""
    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()

    for name, description, sequence in STIMULUS_SET_DEFINITIONS:
        cursor.execute(
            "INSERT INTO stimulus_sets (name, description, created_at) VALUES (?, ?, ?)",
            (name, description, now)
        )
        set_id = cursor.lastrowid
        for position, stimulus_id in enumerate(sequence, start=1):
            cursor.execute(
                "INSERT INTO stimulus_set_items (stimulus_set_id, stimulus_id, position) VALUES (?, ?, ?)",
                (set_id, stimulus_id, position)
            )
    
    print(f"{len(STIMULUS_SET_DEFINITIONS)} sample stimulus sets inserted.")
    conn.commit()

def main():
    """Main function to initialize the database."""
    if os.path.exists(DB_FILE):
        print(f"Database file '{DB_FILE}' already exists. Recreating.")
        os.remove(DB_FILE)
        
    conn = get_db_connection()
    try:
        create_tables(conn)
        insert_sample_data(conn)
        insert_sample_sets(conn)
        print("Database initialization complete.")
    except Exception as e:
        print(f"An error occurred: {e}")
    finally:
        conn.close()

if __name__ == '__main__':
    main()
