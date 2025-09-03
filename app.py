import os
import numpy as np
import face_recognition
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from datetime import datetime

# Import our database functions
from db_manager import DatabaseManager

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

# Initialize directories
def init_directories():
    for directory in ['known_faces', 'unknown_faces', 'static', 'templates']:
        if not os.path.exists(directory):
            os.makedirs(directory)

# Load known faces from database
def load_known_faces():
    db = DatabaseManager()
    known_face_encodings, known_face_ids = db.get_all_face_encodings()
    db.close()
    
    known_face_names = []
    for student_id in known_face_ids:
        db = DatabaseManager()
        name = db.get_student_name(student_id)
        db.close()
        known_face_names.append(name)
    
    return known_face_encodings, known_face_names, known_face_ids

# Routes
@app.route('/')
def index():
    db = DatabaseManager()
    today_attendance = db.get_today_attendance()
    all_students = db.get_all_students()
    db.close()
    
    return render_template('index.html', 
                         today_attendance=today_attendance,
                         students=all_students)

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
    
    # Process the image
    try:
        unknown_image = face_recognition.load_image_file(filename)
        unknown_face_locations = face_recognition.face_locations(unknown_image)
        unknown_face_encodings = face_recognition.face_encodings(unknown_image, unknown_face_locations)
        
        known_face_encodings, known_face_names, known_face_ids = load_known_faces()
        
        recognized_names = []
        
        for face_encoding in unknown_face_encodings:
            if len(known_face_encodings) == 0:
                break
                
            matches = face_recognition.compare_faces(known_face_encodings, face_encoding)
            face_distances = face_recognition.face_distance(known_face_encodings, face_encoding)
            
            if len(face_distances) > 0:
                best_match_index = np.argmin(face_distances)
                
                if matches[best_match_index]:
                    student_id = known_face_ids[best_match_index]
                    name = known_face_names[best_match_index]
                    
                    # Mark attendance
                    db = DatabaseManager()
                    if db.mark_attendance(student_id):
                        recognized_names.append(name)
                    db.close()
        
        if recognized_names:
            flash(f"Attendance marked for: {', '.join(recognized_names)}")
        else:
            flash("No recognized faces or attendance already marked")
    
    except Exception as e:
        flash(f"Error processing image: {str(e)}")
    
    return redirect(url_for('index'))

@app.route('/add_face', methods=['POST'])
def add_face():
    student_id = request.form['student_id']
    first_name = request.form['first_name']
    last_name = request.form['last_name']
    email = request.form.get('email', '')
    
    if 'file' not in request.files:
        flash('No file selected')
        return redirect(request.url)
    
    file = request.files['file']
    if file.filename == '':
        flash('No file selected')
        return redirect(request.url)
    
    # Add student to database
    db = DatabaseManager()
    if not db.add_student(student_id, first_name, last_name, email):
        flash(f"Student ID {student_id} already exists!")
        db.close()
        return redirect(url_for('index'))
    
    # Save the face image
    known_faces_dir = "known_faces"
    if not os.path.exists(known_faces_dir):
        os.makedirs(known_faces_dir)
    
    filename = f"{student_id}.jpg"
    filepath = os.path.join(known_faces_dir, filename)
    file.save(filepath)
    
    # Process the image to get face encoding
    try:
        image = face_recognition.load_image_file(filepath)
        face_encodings = face_recognition.face_encodings(image)
        
        if len(face_encodings) == 0:
            flash("No face detected in the image. Please try again with a clearer image.")
            os.remove(filepath)  # Remove the saved image
        else:
            # Add face encoding to database
            db.add_face_encoding(student_id, face_encodings[0], filepath)
            flash(f"Face added for {first_name} {last_name} ({student_id})")
    
    except Exception as e:
        flash(f"Error processing face: {str(e)}")
    
    db.close()
    return redirect(url_for('index'))

if __name__ == '__main__':
    # Initialize database schema
    import database_schema
    database_schema.create_database_schema()
    
    # Initialize directories
    init_directories()
    
    # Run the application
    app.run(debug=True, host='0.0.0.0', port=5000)