# app_simple.py
import os
import cv2
import numpy as np
from flask import Flask, render_template, request, redirect, url_for, flash
from datetime import datetime
import sqlite3
import base64

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

# Initialize database
def init_db():
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    c.execute('''
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT UNIQUE NOT NULL,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        email TEXT,
        face_encoding BLOB,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    c.execute('''
    CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        date TEXT NOT NULL,
        time TEXT NOT NULL,
        status TEXT DEFAULT 'Present',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    conn.commit()
    conn.close()

# Simple face detection (not recognition)
def detect_faces(image_path):
    # Load the cascade
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    
    # Read the image
    img = cv2.imread(image_path)
    if img is None:
        return []
    
    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Detect faces
    faces = face_cascade.detectMultiScale(gray, 1.1, 4)
    
    return faces

# Manual attendance marking
def mark_attendance_manual(student_id):
    current_date = datetime.now().strftime('%Y-%m-%d')
    current_time = datetime.now().strftime('%H:%M:%S')
    
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    
    # Check if already marked today
    c.execute('SELECT id FROM attendance WHERE student_id = ? AND date = ?', (student_id, current_date))
    if c.fetchone() is None:
        c.execute('INSERT INTO attendance (student_id, date, time, status) VALUES (?, ?, ?, ?)',
                 (student_id, current_date, current_time, 'Present'))
        conn.commit()
        conn.close()
        return True
    
    conn.close()
    return False

@app.route('/')
def index():
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    
    # Get today's attendance
    today = datetime.now().strftime('%Y-%m-%d')
    c.execute('''
    SELECT a.student_id, s.first_name, s.last_name, a.time 
    FROM attendance a 
    JOIN students s ON a.student_id = s.student_id 
    WHERE a.date = ? 
    ORDER BY a.time DESC
    ''', (today,))
    today_attendance = c.fetchall()
    
    # Get all students
    c.execute('SELECT student_id, first_name, last_name FROM students')
    students = c.fetchall()
    
    conn.close()
    
    return render_template('index_simple.html', 
                         today_attendance=today_attendance,
                         students=students)

@app.route('/capture', methods=['POST'])
def capture():
    if 'file' not in request.files:
        flash('No file selected')
        return redirect(request.url)
    
    file = request.files['file']
    if file.filename == '':
        flash('No file selected')
        return redirect(request.url)
    
    # Save the uploaded file
    unknown_faces_dir = "unknown_faces"
    if not os.path.exists(unknown_faces_dir):
        os.makedirs(unknown_faces_dir)
    
    filename = os.path.join(unknown_faces_dir, f"capture_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg")
    file.save(filename)
    
    # Detect faces
    faces = detect_faces(filename)
    
    if len(faces) > 0:
        flash(f"Detected {len(faces)} face(s). Please select the student manually.")
        # Return to page with face detection results
        return render_template('select_student.html', 
                             face_count=len(faces),
                             image_path=filename)
    else:
        flash("No faces detected. Please try again.")
        return redirect(url_for('index'))

@app.route('/mark_attendance', methods=['POST'])
def mark_attendance():
    student_id = request.form['student_id']
    
    if mark_attendance_manual(student_id):
        # Get student name
        conn = sqlite3.connect('attendance.db')
        c = conn.cursor()
        c.execute('SELECT first_name, last_name FROM students WHERE student_id = ?', (student_id,))
        student = c.fetchone()
        conn.close()
        
        if student:
            flash(f"Attendance marked for {student[0]} {student[1]}")
        else:
            flash(f"Attendance marked for student ID: {student_id}")
    else:
        flash("Attendance already marked for today")
    
    return redirect(url_for('index'))

@app.route('/add_student', methods=['POST'])
def add_student():
    student_id = request.form['student_id']
    first_name = request.form['first_name']
    last_name = request.form['last_name']
    email = request.form.get('email', '')
    
    conn = sqlite3.connect('attendance.db')
    c = conn.cursor()
    
    try:
        c.execute('INSERT INTO students (student_id, first_name, last_name, email) VALUES (?, ?, ?, ?)',
                 (student_id, first_name, last_name, email))
        conn.commit()
        flash(f"Student {first_name} {last_name} added successfully!")
    except sqlite3.IntegrityError:
        flash(f"Student ID {student_id} already exists!")
    
    conn.close()
    return redirect(url_for('index'))

if __name__ == '__main__':
    # Initialize database and directories
    init_db()
    for directory in ['known_faces', 'unknown_faces', 'static', 'templates']:
        if not os.path.exists(directory):
            os.makedirs(directory)
    
    app.run(debug=True, host='0.0.0.0', port=5000)