from app import db, login_manager
from flask_login import UserMixin
from datetime import datetime

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class User(UserMixin, db.Model):
    id       = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50))
    usertype = db.Column(db.String(50))          # "Patient", "Doctor", "Admin"
    email    = db.Column(db.String(50), unique=True)
    password = db.Column(db.String(1000))
    is_active = db.Column(db.Boolean, default=True, nullable=False)  # soft-delete

    patients = db.relationship('Patients', backref='user', lazy=True, cascade='all, delete-orphan')
    doctor   = db.relationship('Doctors',  backref='user', uselist=False, cascade='all, delete-orphan')

class Patients(db.Model):
    pid        = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(50))
    gender     = db.Column(db.String(50))
    slot       = db.Column(db.String(50))
    disease    = db.Column(db.String(50))
    time       = db.Column(db.String(50), nullable=False)
    date       = db.Column(db.String(50), nullable=False)
    dept       = db.Column(db.String(50))
    number     = db.Column(db.String(50))
    user_id    = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    doctor_id  = db.Column(db.Integer, db.ForeignKey('doctors.did'), nullable=True)
    is_confirmed = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class Doctors(db.Model):
    did        = db.Column(db.Integer, primary_key=True)
    doctorname = db.Column(db.String(50))
    dept       = db.Column(db.String(50))
    user_id    = db.Column(db.Integer, db.ForeignKey('user.id'), unique=True, nullable=False)

class Trigr(db.Model):
    tid       = db.Column(db.Integer, primary_key=True)
    pid       = db.Column(db.Integer)
    email     = db.Column(db.String(50))
    name      = db.Column(db.String(50))
    action    = db.Column(db.String(50))
    timestamp = db.Column(db.String(50))
