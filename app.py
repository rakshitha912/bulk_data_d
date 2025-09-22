from flask import Flask, request, jsonify
import os
import mysql.connector
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.getcwd(), 'uploads')

# MySQL connection config
db_config = {
    'user': 'root',          # change if needed
    'password': 'YOUR_PASSWORD', 
    'host': 'localhost',
    'database': 'bulk_data_db',
}

# Thread pool for background processing
executor = ThreadPoolExecutor(max_workers=2)

def get_db_connection():
    return mysql.connector.connect(**db_config)

# Background worker to process CSV
def process_csv(file_id, filepath):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Mark file as processing
        cursor.execute("UPDATE file_uploads SET status='processing' WHERE id=%s", (file_id,))
        conn.commit()

        chunk_size = 1000
        for chunk in pd.read_csv(filepath, chunksize=chunk_size):
            data = [tuple(x) for x in chunk.to_numpy()]
            cursor.executemany("INSERT INTO users (id, name, email) VALUES (%s, %s, %s)", data)
            conn.commit()

        # Mark file as done
        cursor.execute("UPDATE file_uploads SET status='done' WHERE id=%s", (file_id,))
        conn.commit()

    except Exception as e:
        # Mark file as failed
        cursor.execute("UPDATE file_uploads SET status='failed' WHERE id=%s", (file_id,))
        conn.commit()
        print("Error:", e)
    finally:
        cursor.close()
        conn.close()

# Upload CSV endpoint
@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    # Save file
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
    file.save(filepath)

    # Insert file metadata
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO file_uploads (filename) VALUES (%s)", (file.filename,))
    file_id = cursor.lastrowid
    conn.commit()
    cursor.close()
    conn.close()

    # Start background processing
    executor.submit(process_csv, file_id, filepath)

    return jsonify({'file_id': file_id, 'status': 'pending'}), 202

# Check file status
@app.route('/status/<int:file_id>')
def status(file_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT status FROM file_uploads WHERE id=%s", (file_id,))
    status = cursor.fetchone()
    cursor.close()
    conn.close()
    if status:
        return jsonify({'file_id': file_id, 'status': status[0]})
    else:
        return jsonify({'error': 'File not found'}), 404

# Get paginated users
@app.route('/users')
def get_users():
    page = int(request.args.get('page', 1))
    limit = int(request.args.get('limit', 10))
    offset = (page - 1) * limit

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users LIMIT %s OFFSET %s", (limit, offset))
    users = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(users)

if __name__ == '__main__':
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    app.run(debug=True)
