import sqlite3
import json
import numpy as np
from datetime import datetime

class DatabaseManager:
    def __init__(self, db_path='attendance.db'):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
    
    def __del__(self):
        if self.conn:
            self.conn.close()
    
    def numpy_to_blob(self, array):
        """Convert numpy array to blob for storage"""
        return json.dumps(array.tolist())
    
    def blob_to_numpy(self, blob):
        """Convert blob back to numpy array"""
        return np.array(json.loads(blob))
    
    def add_student(self, student_id, first_name, last_name, email=None):
        cursor = self.conn.cursor()
        try:
            cursor.execute('''
            INSERT INTO students (student_id, first_name, last_name, email)
            VALUES (?, ?, ?, ?)
            ''', (student_id, first_name, last_name, email))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
    
    def add_face_encoding(self, student_id, face_encoding, image_path):
        encoding_blob = self.numpy_to_blob(face_encoding)
        cursor = self.conn.cursor()
        try:
            cursor.execute('''
            INSERT OR REPLACE INTO face_encodings (student_id, encoding_data, image_path)
            VALUES (?, ?, ?)
            ''', (student_id, encoding_blob, image_path))
            self.conn.commit()
            return True
        except sqlite3.Error as e:
            print(f"Error adding face encoding: {e}")
            return False
    
    def get_all_face_encodings(self):
        cursor = self.conn.cursor()
        cursor.execute('''
        SELECT student_id, encoding_data FROM face_encodings
        ''')
        
        encodings = []
        student_ids = []
        
        for row in cursor.fetchall():
            student_id, encoding_blob = row
            try:
                encoding = self.blob_to_numpy(encoding_blob)
                encodings.append(encoding)
                student_ids.append(student_id)
            except:
                continue
        
        return encodings, student_ids
    
    def get_student_name(self, student_id):
        cursor = self.conn.cursor()
        cursor.execute('SELECT first_name, last_name FROM students WHERE student_id = ?', (student_id,))
        result = cursor.fetchone()
        if result:
            return f"{result[0]} {result[1]}"
        return student_id
    
    def mark_attendance(self, student_id, status='Present'):
        current_date = datetime.now().strftime('%Y-%m-%d')
        current_time = datetime.now().strftime('%H:%M:%S')
        
        cursor = self.conn.cursor()
        
        # Check if already marked today
        cursor.execute('SELECT id FROM attendance WHERE student_id = ? AND date = ?', (student_id, current_date))
        if cursor.fetchone() is None:
            cursor.execute('''
            INSERT INTO attendance (student_id, date, time, status)
            VALUES (?, ?, ?, ?)
            ''', (student_id, current_date, current_time, status))
            self.conn.commit()
            return True
        return False
    
    def get_today_attendance(self):
        today = datetime.now().strftime('%Y-%m-%d')
        cursor = self.conn.cursor()
        cursor.execute('''
        SELECT a.student_id, s.first_name, s.last_name, a.time, a.status
        FROM attendance a
        LEFT JOIN students s ON a.student_id = s.student_id
        WHERE a.date = ?
        ORDER BY a.time DESC
        ''', (today,))
        return cursor.fetchall()
    
    def get_all_students(self):
        cursor = self.conn.cursor()
        cursor.execute('SELECT student_id, first_name, last_name FROM students')
        return cursor.fetchall()