from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg as FigureCanvas
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# Database Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql://root:%40nysql_0510@127.0.0.1/aniidb'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Models
class Teacher(db.Model):
    __tablename__ = 'teachers'
    teacher_id = db.Column(db.Integer, primary_key=True)
    teacher_name = db.Column(db.String(255), nullable=False)

class Subject(db.Model):
    __tablename__ = 'subjects'
    subject_id = db.Column(db.Integer, primary_key=True)
    subject_name = db.Column(db.String(255), nullable=False)

class Branch(db.Model):
    __tablename__ = 'branches'
    branch_id = db.Column(db.Integer, primary_key=True)
    branch_name = db.Column(db.String(255), nullable=False)

class Year(db.Model):
    __tablename__ = 'years'
    year_id = db.Column(db.Integer, primary_key=True)
    year_name = db.Column(db.String(100), nullable=False)

class Section(db.Model):
    __tablename__ = 'sections'
    section_id = db.Column(db.Integer, primary_key=True)
    section_name = db.Column(db.String(255), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.branch_id'))
    year_id = db.Column(db.Integer, db.ForeignKey('years.year_id'))

class TimeSlot(db.Model):
    __tablename__ = 'timetable_slots'
    id = db.Column(db.Integer, primary_key=True)
    day = db.Column(db.String(20), nullable=False)
    time_slot = db.Column(db.String(20), nullable=False)
    subject = db.Column(db.String(100))
    teacher = db.Column(db.String(100))
    branch_id = db.Column(db.Integer, db.ForeignKey('branches.branch_id'))
    year_id = db.Column(db.Integer, db.ForeignKey('years.year_id'))
    section_id = db.Column(db.Integer, db.ForeignKey('sections.section_id'))

# Routes
@app.route('/')
def index():
    branch_id = request.args.get('branch_id')
    year_id = request.args.get('year_id')
    section_id = request.args.get('section_id')

    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    times = ['9:05-9:55', '9:55-10:45', '10:45-11:35', '11:35-12:25', '12:25-1:15', '2:05-3:00', '3:00-3:55', '3:55-4:50']

    slots = []
    if section_id:
        slots = TimeSlot.query.filter_by(section_id=section_id).all()

    branches = Branch.query.all()
    years = Year.query.all()
    sections = Section.query.all()
    subjects = Subject.query.all()
    teachers = Teacher.query.all()

    return render_template('index.html', days=days, times=times, slots=slots, branches=branches, years=years,
                           sections=sections, subjects=subjects, teachers=teachers, selected_branch_id=branch_id,
                           selected_year_id=year_id, selected_section_id=section_id)

@app.route('/save_slot', methods=['POST'])
def save_slot():
    data = request.json
    day = data['day']
    time_slot = data['time']
    subject_name = data['subject']
    teacher_name = data['teacher']
    section_id = data['section_id']

    conflict = TimeSlot.query.filter_by(day=day, time_slot=time_slot, teacher=teacher_name).first()
    if conflict and conflict.section_id != int(section_id):
        return jsonify({'success': False, 'message': f'Conflict: Teacher {teacher_name} already assigned in another section.'})

    existing_slot = TimeSlot.query.filter_by(day=day, time_slot=time_slot, section_id=section_id).first()
    if existing_slot:
        existing_slot.subject = subject_name
        existing_slot.teacher = teacher_name
    else:
        new_slot = TimeSlot(day=day, time_slot=time_slot, subject=subject_name, teacher=teacher_name, section_id=section_id)
        db.session.add(new_slot)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/clear_slot', methods=['POST'])
def clear_slot():
    data = request.json
    day = data['day']
    time_slot = data['time']
    section_id = data['section_id']

    # Find the slot in the database
    slot = TimeSlot.query.filter_by(day=day, time_slot=time_slot, section_id=section_id).first()

    if slot:
        db.session.delete(slot)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Slot cleared successfully'})
    
    return jsonify({'success': False, 'message': 'Slot not found'})

@app.route('/save_timetable_image')
def save_timetable_image():
    section_id = request.args.get('section_id')
    if not section_id:
        flash('Please select a section first.', 'danger')
        return redirect(url_for('index'))

    section = Section.query.get(section_id)
    slots = TimeSlot.query.filter_by(section_id=section_id).all()

    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    times = ['9:05-9:55', '9:55-10:45', '10:45-11:35', '11:35-12:25', '12:25-1:15', '2:05-3:00', '3:00-3:55', '3:55-4:50']

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.axis('tight')
    ax.axis('off')

    data = [['Day/Time'] + times]
    for day in days:
        row = [day]
        for time in times:
            slot_info = next((f"{slot.subject}\n{slot.teacher}" for slot in slots if slot.day == day and slot.time_slot == time), "")
            row.append(slot_info)
        data.append(row)

    table = ax.table(cellText=data, loc='center', cellLoc='center')
    table.auto_set_font_size(False)
    table.set_fontsize(8)
    img_path = f"static/timetables/{section.section_name}_{datetime.now().strftime('%Y%m%d%H%M%S')}.png"
    os.makedirs('static/timetables', exist_ok=True)
    plt.savefig(img_path, bbox_inches='tight')
    plt.close(fig)

    flash('Timetable image saved successfully!', 'success')
    return redirect(url_for('index'))

@app.route('/add_section', methods=['GET', 'POST'])
def add_section():
    branches = Branch.query.all()
    years = Year.query.all()
    if request.method == 'POST':
        section_name = request.form['section_name']
        branch_id = request.form['branch_id']
        year_id = request.form['year_id']

        new_section = Section(section_name=section_name, branch_id=branch_id, year_id=year_id)
        db.session.add(new_section)
        db.session.commit()
        flash('Section added successfully!', 'success')
        return redirect(url_for('index'))
    return render_template('add_section.html', branches=branches, years=years)

@app.route('/add_teacher', methods=['POST'])
def add_teacher():
    teacher_name = request.form['teacher_name']
    new_teacher = Teacher(teacher_name=teacher_name)
    db.session.add(new_teacher)
    db.session.commit()
    flash('Teacher added successfully!', 'success')
    return redirect(url_for('index'))

@app.route('/add_subject', methods=['POST'])
def add_subject():
    subject_name = request.form['subject_name']
    new_subject = Subject(subject_name=subject_name)
    db.session.add(new_subject)
    db.session.commit()
    flash('Subject added successfully!', 'success')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)
