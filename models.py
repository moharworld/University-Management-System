from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
db = SQLAlchemy()

class Owner(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

class SuperAdmin(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    university_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    logo = db.Column(db.String(200))
    is_approved = db.Column(db.Boolean, default=False)
    rejection_reason = db.Column(db.String(500))

class College(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    code = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    logo = db.Column(db.String(200)) 
    super_admin_id = db.Column(db.Integer, db.ForeignKey('super_admin.id'), nullable=False)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150))
    phone = db.Column(db.String(20))
    roll_no = db.Column(db.String(50), unique=True, nullable=False)  # Must be unique & not null
    photo = db.Column(db.String(200))
    status = db.Column(db.String(20), default='pending')  # 'pending', 'approved', 'rejected'

    # General Info
    dob = db.Column(db.Date)
    gender = db.Column(db.String(20))
    nationality = db.Column(db.String(100))
    religion = db.Column(db.String(100))
    address = db.Column(db.Text)
    state = db.Column(db.String(100))
    pincode = db.Column(db.String(20))

    # Family Info
    father_name = db.Column(db.String(150), nullable=False)
    mother_name = db.Column(db.String(150), nullable=False)

    # Admission Info
    college_name = db.Column(db.String(150))
    college_code = db.Column(db.String(50))
    course_name = db.Column(db.String(150), nullable=False)
    entrance_exam = db.Column(db.String(100))
    exam_rank = db.Column(db.String(50))
    rank_card = db.Column(db.String(200))  # File path

    # Education Qualification
    class10_board = db.Column(db.String(150), nullable=False)
    class10_roll = db.Column(db.String(100), nullable=False)
    class10_percentage = db.Column(db.Float, nullable=False)
    class12_board = db.Column(db.String(150), nullable=False)
    class12_roll = db.Column(db.String(100), nullable=False)
    class12_percentage = db.Column(db.Float, nullable=False)

    # Document Paths
    college_id_card = db.Column(db.String(200), nullable=False)  # Required
    class10_marksheet = db.Column(db.String(200), nullable=False)  # Required
    class10_admit_card = db.Column(db.String(200))  # Optional
    class12_marksheet = db.Column(db.String(200), nullable=False)  # Required
    class12_admit_card = db.Column(db.String(200))  # Optional

    # Relationship
    college_id = db.Column(db.Integer, db.ForeignKey('college.id'), nullable=False)
    password = db.Column(db.String(255), nullable=True) 
    college = db.relationship('College', backref='students')

class Notice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    filename = db.Column(db.String(200), nullable=True) 
    file_path = db.Column(db.String(500), nullable=True)  
    notice_type = db.Column(db.String(20), nullable=False) 
    institution = db.Column(db.String(200), nullable=True) 
    university_id = db.Column(db.Integer, db.ForeignKey('super_admin.id'))
    college_id = db.Column(db.Integer, db.ForeignKey('college.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.String(100)) 


class ContactQuery(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    country = db.Column(db.String(100), nullable=False)
    state = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<ContactQuery {self.name}>'