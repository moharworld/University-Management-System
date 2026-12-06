from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length

class UniversityRegisterForm(FlaskForm):
    university_name = StringField('University Name', validators=[DataRequired(), Length(max=150)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    submit = SubmitField('Register')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class CollegeForm(FlaskForm):
    name = StringField('College Name', validators=[DataRequired()])
    code = StringField('College Code', validators=[DataRequired(), Length(max=50)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    submit = SubmitField('Add College')

class StudentForm(FlaskForm):
    name = StringField('Student Name', validators=[DataRequired()])
    roll_no = StringField('Roll Number', validators=[DataRequired()])
    email = StringField('Email (Optional)', validators=[Email()])
    submit = SubmitField('Add Student')