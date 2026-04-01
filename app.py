import os
import time
import uuid
import sqlite3
import io
from flask import Flask, render_template, request, jsonify, send_file, session, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from google import genai
from google.genai import types

app = Flask(__name__)
app.secret_key = "super_secret_key_for_session" 

# --- CONFIGURATION ---
client = genai.Client(
    vertexai=True,
    project='YOUR_ID', # REPLACE WITH YOUR PROJECT ID
    location='us-central1'
)

# --- DATABASE SETUP (SQLite) ---
DB_NAME = "database.db"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    # 1. Users Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    
    # 2. Videos Table (Now storing BLOB data instead of file path)
    c.execute('''
        CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            prompt TEXT,
            video_data BLOB,  -- <--- THIS STORES THE ACTUAL VIDEO FILE
            filename TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')
    
    conn.commit()
    conn.close()

init_db()

# --- ROUTES ---

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        hashed_pw = generate_password_hash(password)
        try:
            conn = get_db_connection()
            c = conn.cursor()
            c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, hashed_pw))
            conn.commit()
            conn.close()
            flash("Registration Successful! Please Login.", "success")
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash("Username already exists!", "error")
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = c.fetchone() 
        conn.close()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('create'))
        else:
            flash("Invalid Username or Password", "error")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

@app.route('/create')
def create():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('create.html')

@app.route('/contact')
def contact():
    team = [
        {'name': 'B. Tejaswini', 'role': 'Guide', 'id': 'Faculty'},
        {'name': 'C. Archana', 'role': 'Student', 'id': '22K91A6738'}
    ]
    return render_template('contact.html', team=team)

# --- NEW: ROUTE TO SERVE VIDEO FROM DB ---
@app.route('/video/<int:video_id>')
def serve_video(video_id):
    conn = get_db_connection()
    video = conn.execute('SELECT video_data, filename FROM videos WHERE id = ?', (video_id,)).fetchone()
    conn.close()

    if video is None:
        return "Video not found", 404

    # Convert binary data back to a file stream
    return send_file(
        io.BytesIO(video['video_data']),
        mimetype='video/mp4',
        as_attachment=False,
        download_name=video['filename']
    )

@app.route('/download/<int:video_id>')
def download_video(video_id):
    conn = get_db_connection()
    video = conn.execute('SELECT video_data, filename FROM videos WHERE id = ?', (video_id,)).fetchone()
    conn.close()

    if video is None:
        return "Video not found", 404

    return send_file(
        io.BytesIO(video['video_data']),
        mimetype='video/mp4',
        as_attachment=True,
        download_name=video['filename']
    )

@app.route('/generate', methods=['POST'])
def generate():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401

    prompt = request.form.get('prompt')
    image_file = request.files.get('image')

    if not prompt:
        return jsonify({"error": "Prompt is required"}), 400

    try:
        print(f"Generating for User {session['username']}: {prompt}")
        
        generate_kwargs = {
            "model": "veo-3.1-fast-generate-001",
            "prompt": prompt,
            "config": types.GenerateVideosConfig(
                number_of_videos=1,
                duration_seconds=8, 
                resolution="1080p", 
                generate_audio=True 
            )
        }
        
        if image_file:
            print(f"Image received: {image_file.filename}")
            image_bytes = image_file.read()
            image_obj = types.Image(
                image_bytes=image_bytes, 
                mime_type=image_file.content_type or 'image/jpeg'
            )
            generate_kwargs["image"] = image_obj

        operation = client.models.generate_videos(**generate_kwargs)

        while not operation.done:
            time.sleep(3)
            operation = client.operations.get(operation)

        if operation.result and operation.result.generated_videos:
            generated_video = operation.result.generated_videos[0]
            
            if hasattr(generated_video, 'video') and generated_video.video.video_bytes:
                video_bytes = generated_video.video.video_bytes # RAW BINARY DATA
                
                filename = f"video_{uuid.uuid4().hex}.mp4"

                # SAVE BINARY DATA TO DATABASE (NO FILE SAVING)
                conn = get_db_connection()
                c = conn.cursor()
                c.execute("INSERT INTO videos (user_id, prompt, video_data, filename) VALUES (?, ?, ?, ?)", 
                          (session['user_id'], prompt, video_bytes, filename))
                
                # Get the ID of the row we just inserted
                new_video_id = c.lastrowid
                conn.commit()
                conn.close()
                
                # Return the URL that points to our database serve route
                return jsonify({"video_url": f"/video/{new_video_id}", "download_url": f"/download/{new_video_id}", "status": "success"})
            
            elif hasattr(generated_video, 'uri'):
                return jsonify({"video_url": generated_video.uri, "status": "success"})
        
        raise Exception("No video returned from API.")

    except Exception as e:
        print(f"Error: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)