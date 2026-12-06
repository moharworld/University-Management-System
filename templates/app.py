from flask import Flask, render_template, redirect, url_for, flash, request, session, current_app, make_response
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, SuperAdmin, College, Student, Owner, Notice, ContactQuery
from config import Config
from functools import wraps
from sqlalchemy.orm import joinedload
from openpyxl.utils import get_column_letter
import time
from datetime import datetime
import pandas as pd
import io            
import os
from werkzeug.utils import secure_filename

#***************************************************************************************************************
#                                        ALL IMAGE AND LOGO UPLOAD SECTION
#***************************************************************************************************************

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Allowed file extensions
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
ALLOWED_PDF_EXTENSIONS = {'pdf'}
ALLOWED_DOC_EXTENSIONS = ALLOWED_IMAGE_EXTENSIONS | ALLOWED_PDF_EXTENSIONS  # Union: images + PDFs

def allowed_file(filename, allowed_extensions):
    """
    Check if the uploaded file has an allowed extension.
    
    Args:
        filename (str): The original filename from the upload
        allowed_extensions (set): Set of allowed file extensions (e.g., ALLOWED_IMAGE_EXTENSIONS)
    
    Returns:
        bool: True if file extension is allowed, False otherwise
    """
    if not filename or '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in allowed_extensions


# -----------------------------
# UNIVERSITY LOGO (Images only)
# -----------------------------
UNIVERSITY_LOGO_UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads', 'university', 'logos')
os.makedirs(UNIVERSITY_LOGO_UPLOAD_FOLDER, exist_ok=True)

# ---------------------------
# COLLEGE LOGO (Images only)
# ---------------------------
COLLEGE_LOGO_UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads', 'college', 'logos')
os.makedirs(COLLEGE_LOGO_UPLOAD_FOLDER, exist_ok=True)

# ----------------------------
# STUDENT PHOTO (Images only)
# ----------------------------
STUDENT_PHOTO_UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads', 'student', 'photos')
os.makedirs(STUDENT_PHOTO_UPLOAD_FOLDER, exist_ok=True)

# ----------------------------------------
# STUDENT DOCUMENTS (Images + PDFs)
# Includes: ID cards, marksheet, admit cards
# ----------------------------------------
STUDENT_DOC_UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads', 'student', 'documents')
os.makedirs(STUDENT_DOC_UPLOAD_FOLDER, exist_ok=True)

# -----------------------
# NOTICES (PDFs only)
# -----------------------
NOTICE_UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads', 'notices')
os.makedirs(NOTICE_UPLOAD_FOLDER, exist_ok=True)

# Initialize Flask App
app = Flask(__name__)
app.config.from_object(Config)
app.config['DEBUG'] = True
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or 'super-secret-key-for-development'
db.init_app(app)


# ===== Create Tables Once =====
_tables_created = False

@app.before_request
def create_tables_once():
    global _tables_created
    if not _tables_created:
        try:
            db.create_all()
            _tables_created = True
            print(" DATABASE TABLES CREATED ON FIRST REQUEST!")
        except Exception as e:
            print(f" DATABASE INIT ERROR: {e}")

# ===== ERROR HANDLER =====
@app.errorhandler(Exception)
def handle_exception(e):
    import traceback
    print("\n" + "="*60)
    print("UNCAUGHT EXCEPTION:")
    traceback.print_exc()
    print("="*60 + "\n")
    if app.debug:
        return f"<h2>DEVELOPMENT ERROR:</h2><pre>{traceback.format_exc()}</pre>", 500
    return "Internal Server Error", 500

# ===== CUSTOM DECORATORS =====

def owner_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'owner_user_id' not in session:
            flash('Please log in as system owner.', 'danger')
            return redirect(url_for('owner_login'))
        return f(*args, **kwargs)
    return decorated_function

def university_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'university_user_id' not in session:
            flash('Please log in as University Admin.', 'danger')
            return redirect(url_for('university_login'))
        return f(*args, **kwargs)
    return decorated_function

def college_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'college_user_id' not in session:
            flash('Please log in as College Admin.', 'danger')
            return redirect(url_for('college_login'))
        return f(*args, **kwargs)
    return decorated_function

#*************************************************************************************************************
#                                                   ALL ROUTES
#*************************************************************************************************************


# ➤ Home Page Route
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/user-portal')
def user_portal():
    return render_template('user_portal.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/notices')
def notices():
    university_notices = Notice.query.filter_by(notice_type='university').all()
    college_notices = Notice.query.filter_by(notice_type='college').all()
    all_notices = sorted(university_notices + college_notices, key=lambda x: x.created_at, reverse=True)

    # Extract unique, non-empty institution names
    universities = sorted({n.institution for n in university_notices if n.institution and n.institution.strip()})
    colleges = sorted({n.institution for n in college_notices if n.institution and n.institution.strip()})

    return render_template(
        'notices.html',
        all_notices=all_notices,
        universities=universities,
        colleges=colleges
    )

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        country = request.form.get('country')
        state = request.form.get('state')

        if not all([name, email, phone, country, state]):
            flash('All fields are required.', 'danger')
            return render_template('contact.html')

        new_query = ContactQuery(
            name=name,
            email=email,
            phone=phone,
            country=country,
            state=state
        )
        db.session.add(new_query)
        db.session.commit()

        flash('Thank you! Your message has been sent.', 'success')
        return redirect(url_for('contact'))

    return render_template('contact.html')

#********************************************************************************************************
#                                       UNIVERSITY REGISTRATION
#********************************************************************************************************

@app.route('/university/register', methods=['GET', 'POST'])
def university_register():
    if request.method == 'POST':
        try:
            university_name = request.form.get('university_name')
            email = request.form.get('email')
            password = request.form.get('password')

            if not all([university_name, email, password]):
                flash('All fields are required.', 'danger')
                return render_template('university/register.html')

            if SuperAdmin.query.filter_by(email=email).first():
                flash('Email already registered!', 'danger')
                return render_template('university/register.html')

            # Handle logo upload
            logo_filename = None
            if 'logo' in request.files:
                file = request.files['logo']
                print(f"[DEBUG] File received: {file.filename if file else 'None'}")
                if file and file.filename != '':
                    if allowed_file(file.filename, ALLOWED_IMAGE_EXTENSIONS):
                        filename = secure_filename(file.filename)
                        timestamp = str(int(time.time()))
                        ext = filename.rsplit('.', 1)[1].lower()
                        logo_filename = f"uni_{timestamp}.{ext}"
                        filepath = os.path.join(UNIVERSITY_LOGO_UPLOAD_FOLDER, logo_filename)
                        print(f"[DEBUG] ABSOLUTE FILE PATH: {os.path.abspath(filepath)}")
                        file.save(filepath)
                        print(f"[DEBUG] Logo saved to: {filepath}")
                    else:
                        flash('Invalid file type. Only PNG, JPG, JPEG, GIF, WEBP allowed.', 'danger')
                        return render_template('university/register.html')
                else:
                    print("[DEBUG] Empty file or no filename")
            else:
                print("[DEBUG] No file in request.files")

            hashed_pw = generate_password_hash(password)
            new_uni = SuperAdmin(
                university_name=university_name,
                email=email,
                password=hashed_pw,
                logo=logo_filename,
                is_approved=False
            )
            db.session.add(new_uni)
            db.session.commit()

            flash('University registered successfully! Please login.', 'success')
            return redirect(url_for('university_login'))

        except Exception as e:
            db.session.rollback()
            flash('Registration failed. Please try again.', 'danger')
            print(f"[REGISTER ERROR] {e}")
            return render_template('university/register.html')

    return render_template('university/register.html')

#*****************************************************************************************************************
#                                             ALL LOGIN ROUTES
#*****************************************************************************************************************

# ➤ Owner Login
@app.route('/owner/login', methods=['GET', 'POST'])
def owner_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        if not email or not password:
            flash('Email and password are required.', 'danger')
            return render_template('owner/login.html')

        owner = Owner.query.filter_by(email=email).first()

        if not owner or not check_password_hash(owner.password, password):
            flash('Invalid email or password.', 'danger')
            return render_template('owner/login.html')

        session['owner_user_id'] = owner.id
        flash('Intelgic login successful!', 'success')
        return redirect(url_for('owner_dashboard'))

    return render_template('owner/login.html')

# ➤ University Login
@app.route('/university/login', methods=['GET', 'POST'])
def university_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        if not email or not password:
            flash('Email and password are required.', 'danger')
            return render_template('university/login.html')

        user = SuperAdmin.query.filter_by(email=email).first()

        if not user:
            flash('No account found with that email.', 'danger')
            return render_template('university/login.html')

        if not check_password_hash(user.password, password):
            flash('Invalid password.', 'danger')
            return render_template('university/login.html')

        if not user.is_approved:
            if hasattr(user, 'rejection_reason') and user.rejection_reason:
                flash(f'Your university account was rejected: {user.rejection_reason}', 'danger')
                return render_template('university/login.html', show_reapply=True, university=user)
            else:
                flash('Your university account is not approved yet. Please contact system administrator.', 'warning')
                return render_template('university/login.html')

        session['university_user_id'] = user.id
        flash('University login successful!', 'success')
        return redirect(url_for('super_admin_dashboard'))

    return render_template('university/login.html')

# ➤ College Login
@app.route('/college/login', methods=['GET', 'POST'])
def college_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        if not email or not password:
            flash('Email and password are required.', 'danger')
            return render_template('college/login.html')

        college = College.query.filter_by(email=email).first()

        if not college or not check_password_hash(college.password, password):
            flash('Invalid email or password.', 'danger')
            return render_template('college/login.html')

        session['college_user_id'] = college.id
        flash('College login successful!', 'success')
        return redirect(url_for('college_dashboard'))

    return render_template('college/login.html')

# ➤ Student Login
@app.route('/student/login', methods=['GET', 'POST'])
def student_login():
    if request.method == 'POST':
        roll_no = request.form.get('roll_no')
        password = request.form.get('password')

        if not roll_no or not password:
            flash('Roll Number and Password are required.', 'danger')
            return render_template('student/login.html')

        student = Student.query.filter_by(roll_no=roll_no).first()

        if not student or not check_password_hash(student.password, password):
            flash('Invalid Roll Number or Password.', 'danger')
            return render_template('student/login.html')

        session['student_user_id'] = student.id
        flash('Student login successful!', 'success')
        return redirect(url_for('student_dashboard'))

    return render_template('student/login.html')

# ➤ First-Time Student Verification
@app.route('/student/first-time', methods=['GET', 'POST'])
def student_first_time():
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        dob_str = request.form.get('dob')
        contact = request.form.get('email_or_mobile', '').strip()

        if not full_name or not dob_str or not contact:
            flash('All fields are required.', 'danger')
            return render_template('student/login.html', show_first_time_form=True)

        try:
            dob = datetime.strptime(dob_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date of birth format.', 'danger')
            return render_template('student/login.html', show_first_time_form=True)

        # Search by name + DOB + (email OR phone)
        student = Student.query.filter(
            Student.name.ilike(full_name),
            Student.dob == dob,
            (Student.email == contact) | (Student.phone == contact)
        ).first()

        if not student:
            flash('No student found with those details. Please check and try again.', 'danger')
            return render_template('student/login.html', show_first_time_form=True)

        # If password already set → not first time
        if student.password:
            flash('You already have a password. Please log in using your Roll Number.', 'info')
            return redirect(url_for('student_login'))

        # Store verified student ID
        session['verified_student_id'] = student.id
        session['first_time_setup'] = True

        return redirect(url_for('student_set_password'))

    return render_template('student/login.html', show_first_time_form=True)


# ➤ Set Password After Verification
@app.route('/student/set-password', methods=['GET', 'POST'])
def student_set_password():
    if 'verified_student_id' not in session or not session.get('first_time_setup'):
        flash('Please verify your identity first.', 'danger')
        return redirect(url_for('student_first_time'))

    student_id = session['verified_student_id']
    student = Student.query.get(student_id)

    if not student:
        session.pop('verified_student_id', None)
        session.pop('first_time_setup', None)
        flash('Verification expired. Please try again.', 'danger')
        return redirect(url_for('student_first_time'))

    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')

        if not password or not confirm_password:
            flash('Password and confirmation are required.', 'danger')
            return render_template('student/set_password.html', student=student)

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('student/set_password.html', student=student)

        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'danger')
            return render_template('student/set_password.html', student=student)

        # Set hashed password
        student.password = generate_password_hash(password)
        db.session.commit()

        # Clean session & log in
        session.pop('verified_student_id', None)
        session.pop('first_time_setup', None)
        session['student_user_id'] = student.id

        flash(f'Password set successfully! Welcome, {student.name}.', 'success')
        return redirect(url_for('student_dashboard'))

    return render_template('student/set_password.html', student=student)

#**************************************************************************************************************
#                                           ALL DASHBOARD ROUTES
#**************************************************************************************************************
# ➤ Owner Dashboard
@app.route('/owner/dashboard')
@owner_login_required
def owner_dashboard():
    owner = Owner.query.get(session['owner_user_id'])
    if not owner:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('owner_login'))

    approved_universities = SuperAdmin.query.filter_by(is_approved=True).all()
    pending_universities = SuperAdmin.query.filter_by(is_approved=False).all()

    return render_template(
        'owner/dashboard.html',
        owner=owner,
        approved_universities=approved_universities,
        pending_universities=pending_universities
    )

# ➤ University Dashboard
@app.route('/super_admin/dashboard')
@university_login_required
def super_admin_dashboard():
    user = SuperAdmin.query.get(session['university_user_id'])
    if not user:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('university_login'))

    if not user.is_approved:
        flash('Your university account is not approved yet. Please contact system administrator.', 'warning')
        return redirect(url_for('university_login'))

    notices = Notice.query.filter_by(
        university_id=user.id,
        notice_type='university'
    ).order_by(Notice.created_at.desc()).all()

    mock_data = {
        'colleges_count': 12,
        'total_students': 8456,
        'enrolled_this_year': "8,456 students",
        'active_colleges': 11,
        'pending_count': 3,
        'graduated_students': 1247,
        'graduation_rate': 89
    }

    return render_template('university/dashboard.html', current_user=user, notices=notices, **mock_data)

# ➤ College Dashboard
@app.route('/college/dashboard')
@college_login_required
def college_dashboard():
    college = College.query.get(session['college_user_id'])
    if not college:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('college_login'))

    mock_data = {
        'students_count': 1200,
        'active_courses': 24,
        'passed_students': 980,
        'total_students': 1200,
        'pending_count': 8,
        'graduated_count': 300,
        'attendance_rate': 94,
        'attendance_percentage': 89.5
    }

    return render_template('college/dashboard.html', current_user=college, **mock_data)

# ➤ Student Dashboard
@app.route('/student/dashboard')
def student_dashboard():
    if 'student_user_id' not in session:
        flash('Please log in to access your dashboard.', 'danger')
        return redirect(url_for('student_login'))

    student = Student.query.get(session['student_user_id'])
    if not student:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('student_login'))

    college = College.query.get(student.college_id)
    return render_template('student/dashboard.html', current_user=student, college=college)

#************************************************************************************************************
#                                    IN THIS SECTION ALL THE OWNER WORK PERFORMED
#************************************************************************************************************

@app.route('/owner/approve_university/<int:uni_id>')
@owner_login_required
def approve_university(uni_id):
    university = SuperAdmin.query.get(uni_id)
    if university:
        university.is_approved = True
        db.session.commit()
        flash(f'{university.university_name} approved successfully!', 'success')
    else:
        flash('University not found.', 'danger')
    return redirect(url_for('owner_dashboard'))

@app.route('/owner/reject_university/<int:uni_id>', methods=['GET', 'POST'])
@owner_login_required
def reject_university(uni_id):
    university = SuperAdmin.query.get(uni_id)
    if not university:
        flash('University not found.', 'danger')
        return redirect(url_for('owner_dashboard'))

    if request.method == 'POST':
        reason = request.form.get('reason', 'No reason provided')
        university.is_approved = False
        university.rejection_reason = reason
        db.session.commit()
        flash(f'{university.university_name} rejected.', 'danger')
        return redirect(url_for('owner_dashboard'))

    return render_template('owner/reject_university.html', university=university)

@app.route('/university/reapply/<int:uni_id>', methods=['GET', 'POST'])
def reapply_university(uni_id):
    university = SuperAdmin.query.get(uni_id)
    if not university:
        flash('University not found.', 'danger')
        return redirect(url_for('university_login'))

    if request.method == 'POST':
        university_name = request.form.get('university_name')
        email = request.form.get('email')

        if not university_name or not email:
            flash('University Name and Email are required.', 'danger')
            return render_template('university/reapply.html', university=university)

        existing = SuperAdmin.query.filter(SuperAdmin.email == email, SuperAdmin.id != uni_id).first()
        if existing:
            flash('Email already registered by another university!', 'danger')
            return render_template('university/reapply.html', university=university)

        university.university_name = university_name
        university.email = email
        university.is_approved = False
        university.rejection_reason = None
        db.session.commit()

        flash('Your re-application has been submitted. Please wait for approval from system administrator.', 'success')
        return redirect(url_for('university_login'))

    return render_template('university/reapply.html', university=university)

@app.route('/owner/approved_universities')
@owner_login_required
def approved_universities_list():
    print("[DEBUG] Route /owner/approved_universities accessed")  # 👈 DEBUG
    owner_id = session.get('owner_user_id')
    if not owner_id:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('owner_login'))

    owner = Owner.query.get(owner_id)
    if not owner:
        flash('Owner account not found. Please login again.', 'danger')
        return redirect(url_for('owner_login'))

    approved_universities = SuperAdmin.query.filter_by(is_approved=True).all()

    return render_template(
        'owner/approved_universities.html',
        owner=owner,
        approved_universities=approved_universities
    )

@app.route('/owner/download_approved_universities_excel')
@owner_login_required
def download_approved_universities_excel():
    owner = Owner.query.get(session['owner_user_id'])
    if not owner:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('owner_login'))

    approved_universities = SuperAdmin.query.filter_by(is_approved=True).all()

    data = []
    for uni in approved_universities:
        data.append({
            'University Name': uni.university_name,
            'Email': uni.email,
            'Logo Filename': uni.logo or 'No Logo',
            'Approved On': uni.created_at.strftime('%Y-%m-%d %H:%M') if hasattr(uni, 'created_at') and uni.created_at else 'N/A',
        })

    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Approved Universities')
        worksheet = writer.sheets['Approved Universities']
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width

    output.seek(0)
    response = make_response(output.read())
    response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response.headers['Content-Disposition'] = f'attachment; filename=approved_universities_{int(time.time())}.xlsx'

    return response

@app.route('/owner/queries')
def owner_queries():
    queries = ContactQuery.query.order_by(ContactQuery.created_at.desc()).all()
    owner = {"username": "Admin"}
    return render_template('owner/owner_queries.html', client_queries=queries, owner=owner)

# ➤ Edit Approved University
@app.route('/owner/edit_university/<int:uni_id>', methods=['GET', 'POST'])
@owner_login_required
def edit_approved_university(uni_id):
    university = SuperAdmin.query.get_or_404(uni_id)
    if request.method == 'POST':
        try:
            university_name = request.form.get('university_name')
            email = request.form.get('email')
            if not university_name or not email:
                flash('University Name and Email are required.', 'danger')
                return render_template('owner/edit_university.html', university=university)

            # Check for email uniqueness (excluding self)
            existing = SuperAdmin.query.filter(
                SuperAdmin.email == email,
                SuperAdmin.id != uni_id
            ).first()
            if existing:
                flash('Email already in use by another university!', 'danger')
                return render_template('owner/edit_university.html', university=university)

            # Handle logo update
            if 'logo' in request.files:
                file = request.files['logo']
                if file and file.filename != '':
                    if allowed_file(file.filename, ALLOWED_IMAGE_EXTENSIONS):
                        filename = secure_filename(file.filename)
                        timestamp = str(int(time.time()))
                        ext = filename.rsplit('.', 1)[1].lower()
                        logo_filename = f"uni_{timestamp}.{ext}"
                        filepath = os.path.join(UNIVERSITY_LOGO_UPLOAD_FOLDER, logo_filename)
                        file.save(filepath)
                        # Delete old logo
                        if university.logo:
                            old_path = os.path.join(UNIVERSITY_LOGO_UPLOAD_FOLDER, university.logo)
                            if os.path.exists(old_path):
                                os.remove(old_path)
                        university.logo = logo_filename
                    else:
                        flash('Invalid logo type. Use PNG, JPG, WEBP, etc.', 'danger')
                        return render_template('owner/edit_university.html', university=university)

            university.university_name = university_name
            university.email = email
            db.session.commit()
            flash('University updated successfully!', 'success')
            return redirect(url_for('approved_universities_list'))
        except Exception as e:
            db.session.rollback()
            flash('Failed to update university.', 'danger')
            print(f"[EDIT UNIVERSITY ERROR] {e}")

    return render_template('owner/edit_university.html', university=university)


# ➤ Delete University (and all related colleges & students)
@app.route('/owner/delete_university/<int:uni_id>', methods=['POST'])
@owner_login_required
def delete_university(uni_id):
    university = SuperAdmin.query.get_or_404(uni_id)

    try:
        # Delete all colleges under this university
        colleges = College.query.filter_by(super_admin_id=uni_id).all()
        for college in colleges:
            # Delete all students in this college
            students = Student.query.filter_by(college_id=college.id).all()
            for student in students:
                if student.photo:
                    photo_path = os.path.join(STUDENT_PHOTO_UPLOAD_FOLDER, student.photo)
                    if os.path.exists(photo_path):
                        os.remove(photo_path)
                db.session.delete(student)

            # Delete college logo
            if college.logo:
                logo_path = os.path.join(COLLEGE_LOGO_UPLOAD_FOLDER, college.logo)
                if os.path.exists(logo_path):
                    os.remove(logo_path)
            db.session.delete(college)

        # Delete university logo
        if university.logo:
            uni_logo_path = os.path.join(UNIVERSITY_LOGO_UPLOAD_FOLDER, university.logo)
            if os.path.exists(uni_logo_path):
                os.remove(uni_logo_path)

        # Finally delete university
        db.session.delete(university)
        db.session.commit()
        flash(f'University "{university.university_name}" and all its data have been permanently deleted.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred during deletion.', 'danger')
        print(f"[DELETE UNIVERSITY ERROR] {e}")

    return redirect(url_for('approved_universities_list'))

#**************************************************************************************************************
#                                 IN THIS SECTION ALL THE UNIVERSITY WORK PERFORMED
#**************************************************************************************************************
# ➤ Forgot Password (Request Reset)
@app.route('/university/forgot_password', methods=['GET', 'POST'])
def university_forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        if not email:
            flash('Please enter your university email.', 'danger')
            return render_template('university/forgot_password.html')
        user = SuperAdmin.query.filter_by(email=email, is_approved=True).first()
        if not user:
            flash('No approved university account found with that email.', 'danger')
            return render_template('university/forgot_password.html')
        # Store email in session for verification
        session['reset_university_email'] = email
        flash('Verification successful. Please set your new password.', 'success')
        return redirect(url_for('university_reset_password'))
    return render_template('university/forgot_password.html')


# ➤ Reset Password (Set New Password)
@app.route('/university/reset_password', methods=['GET', 'POST'])
def university_reset_password():
    if 'reset_university_email' not in session:
        flash('Access denied. Please request a password reset first.', 'danger')
        return redirect(url_for('university_forgot_password'))
    
    email = session['reset_university_email']
    user = SuperAdmin.query.filter_by(email=email, is_approved=True).first()
    if not user:
        session.pop('reset_university_email', None)
        flash('Invalid reset session.', 'danger')
        return redirect(url_for('university_forgot_password'))

    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        if not password or not confirm_password:
            flash('All fields are required.', 'danger')
            return render_template('university/reset_password.html')
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('university/reset_password.html')
        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'danger')
            return render_template('university/reset_password.html')
        
        user.password = generate_password_hash(password)
        db.session.commit()
        session.pop('reset_university_email', None)
        flash('Your password has been updated successfully! You can now log in.', 'success')
        return redirect(url_for('university_login'))
    
    return render_template('university/reset_password.html')

# ➤ Add College
@app.route('/add_college', methods=['GET', 'POST'])
@university_login_required
def add_college():
    user = SuperAdmin.query.get(session['university_user_id'])
    if not user:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('university_login'))

    if request.method == 'POST':
        try:
            college_code = request.form.get('college_code')
            college_name = request.form.get('college_name')
            email = request.form.get('email')
            password = request.form.get('password')

            if not all([college_code, college_name, email, password]):
                flash('All fields are required.', 'danger')
                return render_template('university/add_college.html', current_user=user)

            if College.query.filter_by(code=college_code).first():
                flash('College code already exists!', 'danger')
                return render_template('university/add_college.html', current_user=user)

            if College.query.filter_by(email=email).first():
                flash('Email already registered!', 'danger')
                return render_template('university/add_college.html', current_user=user)

            # Handle logo upload
            logo_filename = None
            if 'logo' in request.files:
                file = request.files['logo']
                if file and file.filename != '':
                    if allowed_file(file.filename, ALLOWED_IMAGE_EXTENSIONS):
                        filename = secure_filename(file.filename)
                        timestamp = str(int(time.time()))
                        ext = filename.rsplit('.', 1)[1].lower()
                        logo_filename = f"college_{timestamp}.{ext}"
                        filepath = os.path.join(COLLEGE_LOGO_UPLOAD_FOLDER, logo_filename)
                        print(f"[DEBUG] College logo saving to: {os.path.abspath(filepath)}")
                        file.save(filepath)
                    else:
                        flash('Invalid file type for logo. Use PNG, JPG, JPEG, GIF, or WEBP.', 'danger')
                        return render_template('university/add_college.html', current_user=user)

            hashed_pw = generate_password_hash(password)
            new_college = College(
                name=college_name,
                code=college_code,
                email=email,
                logo=logo_filename,
                password=hashed_pw,
                super_admin_id=user.id
            )
            db.session.add(new_college)
            db.session.commit()

            flash('College added successfully!', 'success')
            return redirect(url_for('colleges_list'))

        except Exception as e:
            db.session.rollback()
            flash('Failed to add college. Please try again.', 'danger')
            print(f"[ADD COLLEGE ERROR] {e}")
            return render_template('university/add_college.html', current_user=user)

    return render_template('university/add_college.html', current_user=user)

# ➤ Colleges List
@app.route('/colleges_list')
@university_login_required
def colleges_list():
    user = SuperAdmin.query.get(session['university_user_id'])
    if not user:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('university_login'))

    colleges = College.query.filter_by(super_admin_id=user.id).all()
    return render_template('university/colleges_list.html', colleges=colleges, current_user=user)

# ➤ Download Colleges Excel
@app.route('/university/download_colleges_excel')
@university_login_required
def download_colleges_excel():
    user = SuperAdmin.query.get(session['university_user_id'])
    if not user:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('university_login'))

    colleges = College.query.filter_by(super_admin_id=user.id).all()

    data = []
    for college in colleges:
        data.append({
            'College Code': college.code,
            'College Name': college.name,
            'Email': college.email,
            'Logo Filename': college.logo or 'No Logo',
            'University': user.university_name,
        })

    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Colleges')
        worksheet = writer.sheets['Colleges']
        for column in worksheet.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width

    output.seek(0)
    response = make_response(output.read())
    response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response.headers['Content-Disposition'] = f'attachment; filename=colleges_{user.university_name.replace(" ", "_")}_{int(time.time())}.xlsx'
    return response

# ➤ Students Overview
@app.route('/students_overview')
@university_login_required
def students_overview():
    try:
        # Fetch current logged-in university admin (SuperAdmin)
        current_user = SuperAdmin.query.get(session['university_user_id'])
        if not current_user:
            flash('Session expired. Please log in again.', 'danger')
            return redirect(url_for('university_login'))

        # Fetch all colleges (for filtering and mapping)
        colleges = College.query.all()
        college_code_map = {c.id: c.code or c.name or 'N/A' for c in colleges}

        # Fetch all students
        students = Student.query.all()

        print(f"[DEBUG] Found {len(students)} students across {len(colleges)} colleges")
        return render_template(
            'university/students_overview.html',
            students=students,
            colleges=colleges,
            college_code_map=college_code_map,
            current_user=current_user 
        )
    except Exception as e:
        import traceback
        print("\n" + "="*70)
        print("STUDENTS OVERVIEW CRASHED")
        traceback.print_exc()
        print("="*70 + "\n")
        flash('Error loading student overview.', 'danger')
        return redirect(url_for('super_admin_dashboard'))
    
# ➤ Approved student
@app.route('/approve_student/<int:student_id>', methods=['POST'])
@university_login_required
def approve_student(student_id):
    student = Student.query.get_or_404(student_id)
    if student.status != 'pending':
        flash('Student is not pending approval.', 'warning')
        return redirect(url_for('view_student', student_id=student_id))

    # Generate roll number: COLLEGE_CODE + YEAR + 3-digit sequence
    college = College.query.get(student.college_id)
    year = datetime.now().year
    last_student = Student.query.filter(
        Student.college_id == student.college_id,
        Student.roll_no.like(f"{college.code}{year}%")
    ).order_by(Student.roll_no.desc()).first()

    if last_student and last_student.roll_no:
        try:
            last_num = int(last_student.roll_no[-3:])
            new_num = last_num + 1
        except:
            new_num = 1
    else:
        new_num = 1

    roll_no = f"{college.code}{year}{new_num:03d}"
    
    # Ensure uniqueness
    while Student.query.filter_by(roll_no=roll_no).first():
        new_num += 1
        roll_no = f"{college.code}{year}{new_num:03d}"

    student.roll_no = roll_no
    student.status = 'approved'
    db.session.commit()
    flash(f'Student approved! Roll No: {roll_no}', 'success')
    return redirect(url_for('view_student', student_id=student_id))


@app.route('/reject_student/<int:student_id>', methods=['POST'])
@university_login_required
def reject_student(student_id):
    student = Student.query.get_or_404(student_id)
    if student.status != 'pending':
        flash('Student is not pending approval.', 'warning')
        return redirect(url_for('view_student', student_id=student_id))
    
    student.status = 'rejected'
    db.session.commit()
    flash('Student rejected.', 'danger')
    return redirect(url_for('view_student', student_id=student_id))

# ➤ Upload University Notice
@app.route('/university/upload_notice', methods=['GET', 'POST'])
@university_login_required
def upload_university_notice():
    user = SuperAdmin.query.get(session['university_user_id'])
    if not user:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('university_login'))

    # Optional safety check
    if not user.university_name:
        flash('University name is not configured. Contact system admin.', 'danger')
        return redirect(url_for('super_admin_dashboard'))

    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description') or ''
        file = request.files.get('file')

        if not title or not file:
            flash('Title and PDF file are required.', 'danger')
            return render_template('university/upload_notice.html', current_user=user)

        try:
            if file and allowed_file(file.filename, ALLOWED_PDF_EXTENSIONS):
                filename = secure_filename(file.filename)
                timestamp = str(int(time.time()))
                new_filename = f"uni_notice_{timestamp}_{filename}"
                filepath = os.path.join(NOTICE_UPLOAD_FOLDER, new_filename)
                os.makedirs(os.path.dirname(filepath), exist_ok=True)
                file.save(filepath)

                new_notice = Notice(
                    title=title,
                    description=description,
                    filename=new_filename,
                    file_path=filepath,
                    notice_type='university',
                    institution=user.university_name,  # ✅ DYNAMIC, not hardcoded
                    university_id=user.id,
                    created_by=user.university_name
                )
                db.session.add(new_notice)
                db.session.commit()

                flash('University notice uploaded successfully!', 'success')
                return redirect(url_for('super_admin_dashboard'))
            else:
                flash('Only PDF files are allowed for notices.', 'danger')

        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"[NOTICE UPLOAD ERROR] {str(e)}")
            flash('An unexpected error occurred. Please try again later.', 'danger')

    return render_template('university/upload_notice.html', current_user=user)

# ➤ Edit College
@app.route('/edit_college/<int:college_id>', methods=['GET', 'POST'])
@university_login_required
def edit_college(college_id):
    user = SuperAdmin.query.get(session['university_user_id'])
    if not user:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('university_login'))

    college = College.query.filter_by(id=college_id, super_admin_id=user.id).first_or_404()

    if request.method == 'POST':
        try:
            college_code = request.form.get('college_code')
            college_name = request.form.get('college_name')
            email = request.form.get('email')

            if not all([college_code, college_name, email]):
                flash('All fields are required.', 'danger')
                return render_template('university/edit_college.html', college=college, current_user=user)

            # Ensure no duplicate code (excluding current college)
            existing_code = College.query.filter(
                College.code == college_code,
                College.id != college_id
            ).first()
            if existing_code:
                flash('College code already exists!', 'danger')
                return render_template('university/edit_college.html', college=college, current_user=user)

            # Ensure no duplicate email
            existing_email = College.query.filter(
                College.email == email,
                College.id != college_id
            ).first()
            if existing_email:
                flash('Email already registered!', 'danger')
                return render_template('university/edit_college.html', college=college, current_user=user)

            # Handle logo upload (optional)
            if 'logo' in request.files:
                file = request.files['logo']
                if file and file.filename != '':
                    if allowed_file(file.filename, ALLOWED_IMAGE_EXTENSIONS):
                        filename = secure_filename(file.filename)
                        timestamp = str(int(time.time()))
                        ext = filename.rsplit('.', 1)[1].lower()
                        logo_filename = f"college_{timestamp}.{ext}"
                        filepath = os.path.join(COLLEGE_LOGO_UPLOAD_FOLDER, logo_filename)
                        file.save(filepath)
                        college.logo = logo_filename
                    else:
                        flash('Invalid file type for logo. Use PNG, JPG, JPEG, GIF, or WEBP.', 'danger')
                        return render_template('university/edit_college.html', college=college, current_user=user)

            # Update fields
            college.code = college_code
            college.name = college_name
            college.email = email

            db.session.commit()
            flash('College updated successfully!', 'success')
            return redirect(url_for('colleges_list'))

        except Exception as e:
            db.session.rollback()
            flash('Failed to update college. Please try again.', 'danger')
            print(f"[EDIT COLLEGE ERROR] {e}")

    return render_template('university/edit_college.html', college=college, current_user=user)

# ➤ Delete College
@app.route('/delete_college/<int:college_id>', methods=['POST'])
@university_login_required
def delete_college(college_id):
    user = SuperAdmin.query.get(session['university_user_id'])
    if not user:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('university_login'))

    # Ensure the college belongs to this university
    college = College.query.filter_by(id=college_id, super_admin_id=user.id).first_or_404()

    try:
        # Optional: Delete logo file from disk
        if college.logo:
            logo_path = os.path.join(COLLEGE_LOGO_UPLOAD_FOLDER, college.logo)
            if os.path.exists(logo_path):
                os.remove(logo_path)

        db.session.delete(college)
        db.session.commit()
        flash(f'College "{college.name}" has been permanently deleted.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while deleting the college.', 'danger')
        print(f"[DELETE COLLEGE ERROR] {e}")

    return redirect(url_for('colleges_list'))

# ➤ View Student Details (for University Admin)
@app.route('/view_student/<int:student_id>')
@university_login_required
def view_student(student_id):
    # Get current university admin
    current_user = SuperAdmin.query.get(session.get('university_user_id'))
    if not current_user:
        flash('Session expired. Please log in again.', 'danger')
        return redirect(url_for('university_login'))

    # Fetch student with college relationship
    student = Student.query.options(
        joinedload(Student.college)
    ).filter_by(id=student_id).first_or_404()

    # Security: Ensure student's college belongs to current university
    if not student.college:
        flash('Invalid student record: No associated college.', 'danger')
        return redirect(url_for('students_overview'))

    if student.college.super_admin_id != current_user.id:
        flash('Access denied: Student not under your university.', 'danger')
        return redirect(url_for('students_overview'))

    return render_template('university/view_student.html', student=student, current_user=current_user)

#****************************************************************************************************************
#                              IN THIS SECTION ALL THE COLLEGE WORK PERFORMED
#****************************************************************************************************************

# ➤ Forgot Password (College Admin)
@app.route('/college/forgot_password', methods=['GET', 'POST'])
def college_forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        if not email:
            flash('Please enter your college email.', 'danger')
            return render_template('college/forgot_password.html')
        college = College.query.filter_by(email=email).first()
        if not college:
            flash('No college account found with that email.', 'danger')
            return render_template('college/forgot_password.html')
        # Store email in session for verification
        session['reset_college_email'] = email
        flash('Verification successful. Please set your new password.', 'success')
        return redirect(url_for('college_reset_password'))
    return render_template('college/forgot_password.html')


# ➤ Reset Password (College Admin)
@app.route('/college/reset_password', methods=['GET', 'POST'])
def college_reset_password():
    if 'reset_college_email' not in session:
        flash('Access denied. Please request a password reset first.', 'danger')
        return redirect(url_for('college_forgot_password'))
    
    email = session['reset_college_email']
    college = College.query.filter_by(email=email).first()
    if not college:
        session.pop('reset_college_email', None)
        flash('Invalid reset session.', 'danger')
        return redirect(url_for('college_forgot_password'))

    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        if not password or not confirm_password:
            flash('All fields are required.', 'danger')
            return render_template('college/reset_password.html')
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('college/reset_password.html')
        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'danger')
            return render_template('college/reset_password.html')
        
        college.password = generate_password_hash(password)
        db.session.commit()
        session.pop('reset_college_email', None)
        flash('Your password has been updated successfully! You can now log in.', 'success')
        return redirect(url_for('college_login'))
    
    return render_template('college/reset_password.html')

# ➤ Add Student
@app.route('/add_student', methods=['GET', 'POST'])
@college_login_required
def add_student():
    college = College.query.get(session['college_user_id'])
    if not college:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('college_login'))

    if request.method == 'POST':
        try:
            # --- General Info ---
            student_name = request.form.get('student_name', '').strip()
            email = request.form.get('email', '').strip()
            phone = request.form.get('phone', '').strip()
            dob_str = request.form.get('dob')
            gender = request.form.get('gender')
            nationality = request.form.get('nationality', '').strip()
            religion = request.form.get('religion', '').strip()
            address = request.form.get('address', '').strip()
            state = request.form.get('state', '').strip()
            pincode = request.form.get('pincode', '').strip()

            # --- Family Info ---
            father_name = request.form.get('father_name', '').strip()
            mother_name = request.form.get('mother_name', '').strip()

            # --- Admission Info ---
            course_name = request.form.get('course_name', '').strip()
            entrance_exam = request.form.get('entrance_exam')
            exam_rank = request.form.get('exam_rank', '').strip()

            # --- Education ---
            class10_board = request.form.get('class10_board', '').strip()
            class10_roll = request.form.get('class10_roll', '').strip()
            class10_percentage = request.form.get('class10_percentage')
            
            class12_board = request.form.get('class12_board', '').strip()
            class12_roll = request.form.get('class12_roll', '').strip()
            class12_percentage = request.form.get('class12_percentage')

            # --- Validation: Required Fields ---
            required_fields = {
                'Student Name': student_name,
                "Father's Name": father_name,
                "Mother's Name": mother_name,
                'Course Name': course_name,
                'Class 10 Board': class10_board,
                'Class 10 Roll No': class10_roll,
                'Class 10 Percentage': class10_percentage,
                'Class 12 Board': class12_board,
                'Class 12 Roll No': class12_roll,
                'Class 12 Percentage': class12_percentage,
            }

            for field_name, value in required_fields.items():
                if not value:
                    flash(f'{field_name} is required.', 'danger')
                    return render_template('college/add_student.html', current_user=college)

            # Parse percentage
            try:
                class10_percentage = float(class10_percentage)
                class12_percentage = float(class12_percentage)
            except (ValueError, TypeError):
                flash('Invalid percentage values.', 'danger')
                return render_template('college/add_student.html', current_user=college)

            # Parse DOB
            dob = None
            if dob_str:
                try:
                    dob = datetime.strptime(dob_str, '%Y-%m-%d').date()
                except ValueError:
                    flash('Invalid date of birth format.', 'danger')
                    return render_template('college/add_student.html', current_user=college)

            # --- File Uploads Helper ---
            def save_file(file, folder, allowed_ext, prefix):
                if file and file.filename != '':
                    if allowed_file(file.filename, allowed_ext):
                        filename = secure_filename(file.filename)
                        ext = filename.rsplit('.', 1)[1].lower()
                        unique_filename = f"{prefix}_{int(time.time())}.{ext}"
                        filepath = os.path.join(folder, unique_filename)
                        os.makedirs(folder, exist_ok=True)
                        file.save(filepath)
                        return unique_filename
                    else:
                        raise ValueError(f"Invalid file type for {prefix}")
                return None

            # Handle photo
            photo_filename = None
            if 'photo' in request.files:
                photo_file = request.files['photo']
                if photo_file.filename != '':
                    photo_filename = save_file(photo_file, STUDENT_PHOTO_UPLOAD_FOLDER, ALLOWED_IMAGE_EXTENSIONS, 'photo')

            # Handle documents
            try:
                college_id_card = save_file(request.files.get('college_id'), STUDENT_DOC_UPLOAD_FOLDER, ALLOWED_DOC_EXTENSIONS, 'college_id')
                class10_marksheet = save_file(request.files.get('class10_marksheet'), STUDENT_DOC_UPLOAD_FOLDER, ALLOWED_DOC_EXTENSIONS, '10_marksheet')
                class12_marksheet = save_file(request.files.get('class12_marksheet'), STUDENT_DOC_UPLOAD_FOLDER, ALLOWED_DOC_EXTENSIONS, '12_marksheet')
                
                # Optional
                class10_admit = save_file(request.files.get('class10_admit'), STUDENT_DOC_UPLOAD_FOLDER, ALLOWED_DOC_EXTENSIONS, '10_admit')
                class12_admit = save_file(request.files.get('class12_admit'), STUDENT_DOC_UPLOAD_FOLDER, ALLOWED_DOC_EXTENSIONS, '12_admit')
                rank_card = save_file(request.files.get('rank_card'), STUDENT_DOC_UPLOAD_FOLDER, ALLOWED_DOC_EXTENSIONS, 'rank_card')
            except ValueError as e:
                flash(str(e), 'danger')
                return render_template('college/add_student.html', current_user=college)

            # Validate required documents
            if not college_id_card:
                flash('College ID Card is required.', 'danger')
                return render_template('college/add_student.html', current_user=college)
            if not class10_marksheet:
                flash('10th Marksheet is required.', 'danger')
                return render_template('college/add_student.html', current_user=college)
            if not class12_marksheet:
                flash('12th/Diploma Marksheet is required.', 'danger')
                return render_template('college/add_student.html', current_user=college)

            # ✅ FIXED: Use college.code (NOT college.college_code)
            year = datetime.now().year
            existing = Student.query.filter(
                Student.roll_no.like(f"{college.code}_{year}_%")
            ).count()
            seq = existing + 1
            roll_no = f"{college.code}_{year}_{seq:03d}"

            # Create student
            new_student = Student(
                name=student_name,
                email=email,
                phone=phone,
                roll_no=roll_no,
                photo=photo_filename,
                dob=dob,
                gender=gender,
                nationality=nationality,
                religion=religion,
                address=address,
                state=state,
                pincode=pincode,

                father_name=father_name,
                mother_name=mother_name,

                college_name=college.name,      # ✅
                college_code=college.code,      # ✅
                course_name=course_name,
                entrance_exam=entrance_exam,
                exam_rank=exam_rank,
                rank_card=rank_card,

                class10_board=class10_board,
                class10_roll=class10_roll,
                class10_percentage=class10_percentage,
                class12_board=class12_board,
                class12_roll=class12_roll,
                class12_percentage=class12_percentage,

                college_id_card=college_id_card,
                class10_marksheet=class10_marksheet,
                class10_admit_card=class10_admit,
                class12_marksheet=class12_marksheet,
                class12_admit_card=class12_admit,

                college_id=college.id
            )

            db.session.add(new_student)
            db.session.commit()

            flash(f'Student added successfully! Roll No: {roll_no}', 'success')
            return redirect(url_for('students_list'))

        except Exception as e:
            db.session.rollback()
            flash('Failed to add student. Please try again.', 'danger')
            print(f"[ADD STUDENT ERROR] {e}")
            return render_template('college/add_student.html', current_user=college)

    return render_template('college/add_student.html', current_user=college)

# ➤ Students List
@app.route('/students_list')
@college_login_required
def students_list():
    try:
        college_id = session.get('college_user_id')
        if not college_id:
            flash('Session expired. Please log in again.', 'danger')
            return redirect(url_for('college_login'))

        college = College.query.get(college_id)
        if not college:
            flash('College account not found. Please log in again.', 'danger')
            return redirect(url_for('college_login'))

        # Load students with college relationship (for safety, though not strictly needed in template)
        students = Student.query.filter_by(college_id=college.id).all()

        return render_template(
            'college/students_list.html',
            students=students,
            current_user=college
        )

    except Exception as e:
        import traceback
        print("\n" + "="*70)
        print("STUDENT LIST CRASHED")
        traceback.print_exc()
        print("="*70 + "\n")
        flash('An error occurred while loading the student list.', 'danger')
        return redirect(url_for('college_dashboard'))

# ➤ Download Students Excel
@app.route('/college/download_students_excel')
@college_login_required
def download_students_excel():
    college = College.query.get(session['college_user_id'])
    if not college:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('college_login'))

    # Fetch students with college relationship (safe access to college.code)
    students = Student.query.filter_by(college_id=college.id).all()

    data = []
    for student in students:
        data.append({
            'Name': student.name or 'N/A',
            'University Roll No': student.roll_no or 'Pending Approval',
            'Email': student.email or 'N/A',
            'Phone': student.phone or 'N/A',
            'Status': student.status or 'pending',
            'Photo Filename': student.photo or 'No Photo',
            'College Code': college.code or 'N/A',  # ✅ Use college.code (not college_code)
        })

    # Handle empty case
    if not data:
        data = [{
            'Name': 'N/A',
            'University Roll No': 'N/A',
            'Email': 'N/A',
            'Phone': 'N/A',
            'Status': 'N/A',
            'Photo Filename': 'N/A',
            'College Code': college.code or 'N/A'
        }]

    df = pd.DataFrame(data)
    output = io.BytesIO()
    
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Students')
        worksheet = writer.sheets['Students']
        
        # Auto-adjust column widths
        for idx, column in enumerate(worksheet.columns, 1):
            max_length = 0
            column_letter = get_column_letter(idx)
            for cell in column:
                try:
                    if cell.value and len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            worksheet.column_dimensions[column_letter].width = adjusted_width

    output.seek(0)
    # ✅ Use college.code in filename (not college_code)
    filename = f"students_{college.code or 'college'}_{int(time.time())}.xlsx"
    response = make_response(output.read())
    response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response.headers['Content-Disposition'] = f'attachment; filename={filename}'

    return response

# ➤ Upload College Notice
@app.route('/college/upload_notice', methods=['GET', 'POST'])
@college_login_required
def upload_college_notice():
    college = College.query.get(session['college_user_id'])
    if not college:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('college_login'))

    # Optional safety check
    if not college.name:
        flash('College name is not set. Contact university admin.', 'danger')
        return redirect(url_for('college_dashboard'))

    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description') or ''
        file = request.files.get('file')

        if not title or not file:
            flash('Title and PDF file are required.', 'danger')
            return render_template('college/upload_notice.html', current_user=college)

        try:
            if file and allowed_file(file.filename, ALLOWED_PDF_EXTENSIONS):
                filename = secure_filename(file.filename)
                timestamp = str(int(time.time()))
                new_filename = f"college_notice_{timestamp}_{filename}"
                filepath = os.path.join(NOTICE_UPLOAD_FOLDER, new_filename)
                os.makedirs(os.path.dirname(filepath), exist_ok=True)
                file.save(filepath)

                new_notice = Notice(
                    title=title,
                    description=description,
                    filename=new_filename,
                    file_path=filepath,
                    notice_type='college',
                    institution=college.name,  # ✅ DYNAMIC college name
                    college_id=college.id,
                    created_by=college.name
                )
                db.session.add(new_notice)
                db.session.commit()

                flash('College notice uploaded successfully!', 'success')
                return redirect(url_for('college_dashboard'))
            else:
                flash('Only PDF files are allowed for notices.', 'danger')

        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"[COLLEGE NOTICE UPLOAD ERROR] {str(e)}")
            flash('An unexpected error occurred. Please try again later.', 'danger')

    return render_template('college/upload_notice.html', current_user=college)

# ➤ Edit Student
import os
import time
from datetime import datetime
from werkzeug.utils import secure_filename
from flask import render_template, request, redirect, url_for, flash, session

# Ensure these are defined in your app config
STUDENT_PHOTO_UPLOAD_FOLDER = 'static/uploads/student/photos'
STUDENT_DOC_UPLOAD_FOLDER = 'static/uploads/student/docs'
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
ALLOWED_DOC_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

def allowed_file(filename, allowed_extensions):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions

@app.route('/edit_student/<int:student_id>', methods=['GET', 'POST'])
@college_login_required
def edit_student(student_id):
    college = College.query.get(session['college_user_id'])
    if not college:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('college_login'))

    student = Student.query.filter_by(id=student_id, college_id=college.id).first_or_404()

    if request.method == 'POST':
        try:
            # --- General Info ---
            student_name = request.form.get('student_name', '').strip()
            email = request.form.get('email', '').strip() or None
            phone = request.form.get('phone', '').strip() or None
            dob_str = request.form.get('dob')
            gender = request.form.get('gender') or None
            nationality = request.form.get('nationality', '').strip() or None
            religion = request.form.get('religion', '').strip() or None
            address = request.form.get('address', '').strip() or None
            state = request.form.get('state', '').strip() or None
            pincode = request.form.get('pincode', '').strip() or None

            # --- Family Info ---
            father_name = request.form.get('father_name', '').strip()
            mother_name = request.form.get('mother_name', '').strip()

            # --- Admission Info ---
            course_name = request.form.get('course_name', '').strip()
            entrance_exam = request.form.get('entrance_exam', '').strip() or None  # ← Allow empty string → None
            exam_rank = request.form.get('exam_rank', '').strip() or None

            # --- Education ---
            class10_board = request.form.get('class10_board', '').strip()
            class10_roll = request.form.get('class10_roll', '').strip()
            class10_percentage = request.form.get('class10_percentage')

            class12_board = request.form.get('class12_board', '').strip()
            class12_roll = request.form.get('class12_roll', '').strip()
            class12_percentage = request.form.get('class12_percentage')

            # --- Validation: Required Fields ---
            required_fields = {
                'Student Name': student_name,
                "Father's Name": father_name,
                "Mother's Name": mother_name,
                'Course Name': course_name,
                'Class 10 Board': class10_board,
                'Class 10 Roll No': class10_roll,
                'Class 10 Percentage': class10_percentage,
                'Class 12 Board': class12_board,
                'Class 12 Roll No': class12_roll,
                'Class 12 Percentage': class12_percentage,
            }

            for field_name, value in required_fields.items():
                if not value:
                    flash(f'{field_name} is required.', 'danger')
                    return render_template('college/edit_student.html', student=student, current_user=college)

            # Parse percentages
            try:
                class10_percentage = float(class10_percentage)
                class12_percentage = float(class12_percentage)
            except (ValueError, TypeError):
                flash('Invalid percentage values.', 'danger')
                return render_template('college/edit_student.html', student=student, current_user=college)

            # Parse DOB
            dob = None
            if dob_str:
                try:
                    dob = datetime.strptime(dob_str, '%Y-%m-%d').date()
                except ValueError:
                    flash('Invalid date of birth format.', 'danger')
                    return render_template('college/edit_student.html', student=student, current_user=college)

            # --- Handle Photo Upload ---
            if 'photo' in request.files:
                photo_file = request.files['photo']
                if photo_file and photo_file.filename != '':
                    if allowed_file(photo_file.filename, ALLOWED_IMAGE_EXTENSIONS):
                        # Delete old photo
                        if student.photo:
                            old_path = os.path.join(STUDENT_PHOTO_UPLOAD_FOLDER, student.photo)
                            if os.path.exists(old_path):
                                os.remove(old_path)
                        # Save new
                        filename = secure_filename(photo_file.filename)
                        ext = filename.rsplit('.', 1)[1].lower()
                        new_filename = f"photo_{int(time.time())}.{ext}"
                        filepath = os.path.join(STUDENT_PHOTO_UPLOAD_FOLDER, new_filename)
                        os.makedirs(STUDENT_PHOTO_UPLOAD_FOLDER, exist_ok=True)
                        photo_file.save(filepath)
                        student.photo = new_filename
                    else:
                        flash('Invalid photo type. Use PNG, JPG, JPEG, GIF, or WEBP.', 'danger')
                        return render_template('college/edit_student.html', student=student, current_user=college)

            # --- Handle Document Uploads (Replace if new file provided) ---
            def replace_file(file, current_filename, folder, allowed_ext, prefix):
                if file and file.filename != '':
                    if allowed_file(file.filename, allowed_ext):
                        # Delete old file
                        if current_filename:
                            old_path = os.path.join(folder, current_filename)
                            if os.path.exists(old_path):
                                os.remove(old_path)
                        # Save new
                        filename = secure_filename(file.filename)
                        ext = filename.rsplit('.', 1)[1].lower()
                        new_name = f"{prefix}_{int(time.time())}.{ext}"
                        filepath = os.path.join(folder, new_name)
                        os.makedirs(folder, exist_ok=True)
                        file.save(filepath)
                        return new_name
                    else:
                        raise ValueError(f"Invalid file type for {prefix}")
                return current_filename  # Keep existing if no new upload

            try:
                student.college_id_card = replace_file(
                    request.files.get('college_id'),
                    student.college_id_card,
                    STUDENT_DOC_UPLOAD_FOLDER,
                    ALLOWED_DOC_EXTENSIONS,
                    'college_id'
                )
                student.class10_marksheet = replace_file(
                    request.files.get('class10_marksheet'),
                    student.class10_marksheet,
                    STUDENT_DOC_UPLOAD_FOLDER,
                    ALLOWED_DOC_EXTENSIONS,
                    '10_marksheet'
                )
                student.class12_marksheet = replace_file(
                    request.files.get('class12_marksheet'),
                    student.class12_marksheet,
                    STUDENT_DOC_UPLOAD_FOLDER,
                    ALLOWED_DOC_EXTENSIONS,
                    '12_marksheet'
                )
                student.class10_admit_card = replace_file(
                    request.files.get('class10_admit'),
                    student.class10_admit_card,
                    STUDENT_DOC_UPLOAD_FOLDER,
                    ALLOWED_DOC_EXTENSIONS,
                    '10_admit'
                )
                student.class12_admit_card = replace_file(
                    request.files.get('class12_admit'),
                    student.class12_admit_card,
                    STUDENT_DOC_UPLOAD_FOLDER,
                    ALLOWED_DOC_EXTENSIONS,
                    '12_admit'
                )
                student.rank_card = replace_file(
                    request.files.get('rank_card'),
                    student.rank_card,
                    STUDENT_DOC_UPLOAD_FOLDER,
                    ALLOWED_DOC_EXTENSIONS,
                    'rank_card'
                )
            except ValueError as e:
                flash(str(e), 'danger')
                return render_template('college/edit_student.html', student=student, current_user=college)

            # --- Update ALL editable fields ---
            student.name = student_name
            student.email = email
            student.phone = phone
            student.dob = dob
            student.gender = gender
            student.nationality = nationality
            student.religion = religion
            student.address = address
            student.state = state
            student.pincode = pincode

            student.father_name = father_name
            student.mother_name = mother_name

            student.course_name = course_name
            student.entrance_exam = entrance_exam      # ← Now correctly handles empty → None
            student.exam_rank = exam_rank

            student.class10_board = class10_board
            student.class10_roll = class10_roll
            student.class10_percentage = class10_percentage
            student.class12_board = class12_board
            student.class12_roll = class12_roll
            student.class12_percentage = class12_percentage

            # ⚠️ DO NOT update: roll_no, college_name, college_code, college_id, status

            db.session.commit()
            flash('Student updated successfully!', 'success')
            return redirect(url_for('students_list'))

        except Exception as e:
            db.session.rollback()
            flash('Failed to update student. Please try again.', 'danger')
            print(f"[EDIT STUDENT ERROR] {e}")
            return render_template('college/edit_student.html', student=student, current_user=college)

    # GET request: render form with current student data
    return render_template('college/edit_student.html', student=student, current_user=college)

# ➤ Delete Student
@app.route('/delete_student/<int:student_id>', methods=['POST'])
@college_login_required
def delete_student(student_id):
    college = College.query.get(session['college_user_id'])
    if not college:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('college_login'))

    student = Student.query.filter_by(id=student_id, college_id=college.id).first_or_404()

    try:
        def safe_remove(filepath):
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
            except Exception as e:
                print(f"[WARNING] Could not delete file: {filepath} - {e}")

        # Delete photo
        if student.photo:
            safe_remove(os.path.join(app.root_path, STUDENT_PHOTO_UPLOAD_FOLDER, student.photo))

        # Delete ALL documents (including rank_card!)
        doc_fields = [
            'college_id_card',
            'class10_marksheet',
            'class10_admit_card',
            'class12_marksheet',
            'class12_admit_card',
            'rank_card'  # ← This was missing!
        ]
        for field in doc_fields:
            filename = getattr(student, field, None)
            if filename:
                safe_remove(os.path.join(app.root_path, STUDENT_DOC_UPLOAD_FOLDER, filename))

        # Delete student from DB
        db.session.delete(student)
        db.session.commit()

        flash(f'Student "{student.name}" and all associated files have been deleted.', 'success')

    except Exception as e:
        db.session.rollback()
        flash('An error occurred while deleting the student.', 'danger')
        print(f"[DELETE STUDENT ERROR] {e}")

    return redirect(url_for('students_list'))

#****************************************************************************************************************
#                                IN THIS SECTION ALL STUDENT WORK PERFORMED
#****************************************************************************************************************

# ➤ Student Forgot Password 
@app.route('/student/forgot_password', methods=['GET', 'POST'])
def student_forgot_password():
    if request.method == 'POST':
        roll_no = request.form.get('roll_no')
        if not roll_no:
            flash('Please enter your Roll Number.', 'danger')
            return render_template('student/forgot_password.html')
        student = Student.query.filter_by(roll_no=roll_no).first()
        if not student:
            flash('No student found with that Roll Number.', 'danger')
            return render_template('student/forgot_password.html')

        session['reset_student_roll'] = roll_no
        flash('Verification successful. Please set your new password.', 'success')
        return redirect(url_for('student_reset_password'))
    return render_template('student/forgot_password.html')


# ➤ Student Reset Password 
@app.route('/student/reset_password', methods=['GET', 'POST'])
def student_reset_password():
    if 'reset_student_roll' not in session:
        flash('Access denied. Please request a password reset first.', 'danger')
        return redirect(url_for('student_forgot_password'))
    
    roll_no = session['reset_student_roll']
    student = Student.query.filter_by(roll_no=roll_no).first()
    if not student:
        session.pop('reset_student_roll', None)
        flash('Invalid reset session.', 'danger')
        return redirect(url_for('student_forgot_password'))

    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        if not password or not confirm_password:
            flash('All fields are required.', 'danger')
            return render_template('student/reset_password.html')
        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('student/reset_password.html')
        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'danger')
            return render_template('student/reset_password.html')
        
        student.password = generate_password_hash(password)
        db.session.commit()
        session.pop('reset_student_roll', None)
        flash('Your password has been updated! You can now log in.', 'success')
        return redirect(url_for('student_login'))
    
    return render_template('student/reset_password.html')


@app.route('/student/profile')
def student_profile():
    if 'student_user_id' not in session:
        return redirect(url_for('student_login'))
    student = Student.query.get(session['student_user_id'])
    college = College.query.get(student.college_id)
    return render_template('student/profile.html', current_user=student, college=college)

@app.route('/student/results')
def student_results():
    if 'student_user_id' not in session:
        return redirect(url_for('student_login'))
    return "Student Results Page (Coming Soon)"

#*************************************************************************************************************
#                                              ALL LOGOUT ROUTES
#*************************************************************************************************************

@app.route('/owner/logout')
def owner_logout():
    session.pop('owner_user_id', None)
    flash('Owner session ended.', 'info')
    return redirect(url_for('owner_login'))

@app.route('/university/logout')
def university_logout():
    session.pop('university_user_id', None)
    flash('University session ended.', 'info')
    return redirect(url_for('university_login'))

@app.route('/college/logout')
def college_logout():
    session.pop('college_user_id', None)
    flash('College session ended.', 'info')
    return redirect(url_for('college_login'))

@app.route('/student/logout')
def student_logout():
    session.pop('student_user_id', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('student_login'))

#***************************************************************************************************************
# **************************************************************************************************************


# ➤ Placeholder Routes
@app.route('/pending_requests')
@university_login_required
def pending_requests():
    return "Pending Requests (Coming Soon)"

@app.route('/college/profile')
@college_login_required
def college_profile():
    college = College.query.get(session['college_user_id'])
    if not college:
        flash('Session expired. Please login again.', 'danger')
        return redirect(url_for('college_login'))
    return render_template('college/profile.html', current_user=college)

@app.route('/pending_approvals')
@college_login_required
def pending_approvals():
    return "Pending Approvals (Coming Soon)"

@app.route('/graduated_students')
@college_login_required
def graduated_students():
    return "Graduated Students (Coming Soon)"

# ➤ Manual DB Init
@app.route('/init-db')
def init_db_route():
    try:
        db.create_all()
        return "Database initialized successfully!"
    except Exception as e:
        return f"Database init failed: {str(e)}"



# ===== RUN APP =====
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)