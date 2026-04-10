from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required, current_user, login_user, logout_user
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from app import db, mail
from app.models import User, Patients, Doctors, Trigr
from sqlalchemy import or_
from datetime import datetime, date
from flask_mail import Message
import logging

main = Blueprint('main', __name__)

# ── Decorators ─────────────────────────────────────────────────────────────────

def admin_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if current_user.usertype != "Admin":
            flash("Admins only.", "danger")
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated


# ── Helpers ────────────────────────────────────────────────────────────────────

def log_action(pid, email, name, action):
    trigger = Trigr(pid=pid, email=email, name=name, action=action,
                    timestamp=str(datetime.now()))
    db.session.add(trigger)
    db.session.commit()


def send_booking_email(user_email, name, slot, date_str, dept, time_str):
    try:
        msg = Message(
            subject="Booking Confirmed — Hospital Management System",
            recipients=[user_email],
            body=(
                f"Dear {name},\n\n"
                f"Your appointment has been confirmed.\n\n"
                f"Details:\n"
                f"  Department : {dept}\n"
                f"  Date       : {date_str}\n"
                f"  Slot       : {slot}\n"
                f"  Time       : {time_str}\n\n"
                f"Thank you for choosing us.\n"
                f"Hospital Management System"
            )
        )
        mail.send(msg)
    except Exception as e:
        logging.warning(f"Email send failed: {e}")


# ── Public / General ───────────────────────────────────────────────────────────

@main.route('/')
def index():
    total_patients          = Patients.query.count()
    total_doctors           = Doctors.query.count()
    total_departments       = db.session.query(Doctors.dept).distinct().count()
    completed_appointments  = Patients.query.filter_by(is_confirmed=True).count()
    return render_template('index.html',
                           total_patients=total_patients,
                           total_doctors=total_doctors,
                           total_departments=total_departments,
                           completed_appointments=completed_appointments)


@main.route('/test')
def test():
    try:
        db.session.query(User).all()
        return 'Database connected.'
    except Exception:
        return 'Database NOT connected.'


@main.route('/map')
def map():
    return render_template('map.html')


# ── Auth ───────────────────────────────────────────────────────────────────────

@main.route('/signup', methods=['POST', 'GET'])
def signup():
    if request.method == "POST":
        username = request.form.get('username')
        usertype = request.form.get('usertype')
        email    = request.form.get('email')
        password = request.form.get('password')

        if User.query.filter_by(email=email).first():
            flash("Email already exists.", "warning")
            return render_template('signup.html')

        encpassword = generate_password_hash(password)
        new_user = User(username=username, usertype=usertype,
                        email=email, password=encpassword)
        db.session.add(new_user)
        db.session.commit()

        if usertype == "Doctor":
            new_doctor = Doctors(user_id=new_user.id,
                                 doctorname=username, dept="General")
            db.session.add(new_doctor)
            db.session.commit()

        flash("Signup successful. Please login.", "success")
        return render_template('login.html')

    return render_template('signup.html')


@main.route('/login', methods=['POST', 'GET'])
def login():
    if request.method == "POST":
        email    = request.form.get('email')
        password = request.form.get('password')
        user     = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            if not user.is_active:
                flash("Account deactivated. Contact admin.", "danger")
                return render_template('login.html')
            login_user(user)
            flash("Login successful.", "primary")
            return redirect(url_for('main.index'))
        else:
            flash("Invalid credentials.", "danger")
            return render_template('login.html')

    return render_template('login.html')


@main.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Logged out.", "warning")
    return redirect(url_for('main.login'))


# ── Doctors ────────────────────────────────────────────────────────────────────

@main.route('/doctors', methods=['POST', 'GET'])
@login_required
def doctors():
    if request.method == "POST":
        # Bug fix #5: only Doctors (or Admins) may POST
        if current_user.usertype not in ("Doctor", "Admin"):
            flash("Unauthorized.", "danger")
            return redirect(url_for('main.doctors'))

        action = request.form.get('action')
        email  = request.form.get('email')
        user   = User.query.filter_by(email=email).first()

        if not user:
            flash("User not found.", "danger")
            return redirect(url_for('main.doctors'))

        if action == 'update_dept':
            existing_doctor = Doctors.query.filter_by(user_id=user.id).first()
            if existing_doctor:
                new_dept = request.form.get('new_dept')
                existing_doctor.dept = new_dept
                db.session.commit()
                flash("Department updated.", "success")
        else:
            doctorname = request.form.get('doctorname')
            dept       = request.form.get('dept')
            new_doctor = Doctors(user_id=user.id, doctorname=doctorname, dept=dept)
            db.session.add(new_doctor)
            db.session.commit()
            flash("Doctor information stored.", "primary")

    current_doctor = None
    if current_user.is_authenticated and current_user.usertype == "Doctor":
        current_doctor = Doctors.query.filter_by(user_id=current_user.id).first()

    all_depts = db.session.query(Doctors.dept).distinct().all()
    dept_list = [d[0] for d in all_depts if d[0]]

    return render_template('doctor.html',
                           current_doctor=current_doctor,
                           dept_list=dept_list)


# ── Patients / Bookings ────────────────────────────────────────────────────────

@main.route('/patients', methods=['POST', 'GET'])
@login_required
def patient():
    doct = Doctors.query.all()

    if request.method == "POST":
        name    = request.form.get('name')
        gender  = request.form.get('gender')
        slot    = request.form.get('slot')
        disease = request.form.get('disease')
        time_   = request.form.get('time')
        date_   = request.form.get('date')
        dept    = request.form.get('dept')
        number  = request.form.get('number')

        # Bug fix #4: always use current_user — ignore email from form
        # Bug fix B: conflict detection
        duplicate = Patients.query.filter_by(
            user_id=current_user.id,
            dept=dept,
            date=date_,
            slot=slot
        ).first()
        if duplicate:
            flash("You already have a booking for this department, slot, and date.", "warning")
            return redirect(url_for('main.patient'))

        new_patient = Patients(
            user_id=current_user.id,
            name=name, gender=gender, slot=slot,
            disease=disease, time=time_, date=date_,
            dept=dept, number=number
        )
        db.session.add(new_patient)
        db.session.commit()

        log_action(new_patient.pid, current_user.email, name, "Booking Created")

        # Feature C: email notification
        send_booking_email(current_user.email, name, slot, date_, dept, time_)

        flash("Booking confirmed.", "info")

    return render_template('patient.html', doct=doct)


@main.route('/bookings', methods=['POST', 'GET'])
@login_required
def bookings():
    if request.method == "POST":
        action = request.form.get('action')
        pid    = request.form.get('pid')

        if action == 'confirm':
            # Bug fix #3: only Doctors/Admins may confirm
            if current_user.usertype not in ("Doctor", "Admin"):
                flash("Unauthorized.", "danger")
                return redirect(url_for('main.bookings'))

            booking = Patients.query.filter_by(pid=pid).first()
            if booking:
                booking.is_confirmed = True
                db.session.commit()
                flash("Patient visit confirmed.", "success")
        return redirect(url_for('main.bookings'))

    if current_user.usertype == "Doctor":
        doctor = Doctors.query.filter_by(user_id=current_user.id).first()
        if doctor:
            active_bookings  = Patients.query.filter_by(dept=doctor.dept, is_confirmed=False).all()
            history_bookings = Patients.query.filter_by(dept=doctor.dept, is_confirmed=True).all()
        else:
            active_bookings  = Patients.query.filter_by(is_confirmed=False).all()
            history_bookings = Patients.query.filter_by(is_confirmed=True).all()
        return render_template('booking.html',
                               active_bookings=active_bookings,
                               history_bookings=history_bookings,
                               is_doctor=True)

    elif current_user.usertype == "Admin":
        active_bookings  = Patients.query.filter_by(is_confirmed=False).all()
        history_bookings = Patients.query.filter_by(is_confirmed=True).all()
        return render_template('booking.html',
                               active_bookings=active_bookings,
                               history_bookings=history_bookings,
                               is_doctor=True)

    else:
        active_bookings  = Patients.query.filter_by(user_id=current_user.id, is_confirmed=False).all()
        history_bookings = Patients.query.filter_by(user_id=current_user.id, is_confirmed=True).all()
        return render_template('booking.html',
                               active_bookings=active_bookings,
                               history_bookings=history_bookings,
                               is_doctor=False)


@main.route("/edit/<string:pid>", methods=['POST', 'GET'])
@login_required
def edit(pid):
    post = Patients.query.filter_by(pid=pid).first()
    if not post:
        flash("Booking not found.", "danger")
        return redirect(url_for('main.bookings'))

    # Bug fix #2: ownership check
    if current_user.usertype == "Patient" and post.user_id != current_user.id:
        flash("Unauthorized.", "danger")
        return redirect(url_for('main.bookings'))

    if request.method == "POST":
        name    = request.form.get('name')
        gender  = request.form.get('gender')
        slot    = request.form.get('slot')
        disease = request.form.get('disease')
        time_   = request.form.get('time')
        date_   = request.form.get('date')
        dept    = request.form.get('dept')
        number  = request.form.get('number')

        post.name    = name
        post.gender  = gender
        post.slot    = slot
        post.disease = disease
        post.time    = time_
        post.date    = date_
        post.dept    = dept
        post.number  = number
        db.session.commit()

        log_action(pid, current_user.email, name, "Booking Updated")
        flash("Booking updated.", "success")
        return redirect(url_for('main.bookings'))

    return render_template('edit.html', posts=post)


@main.route("/delete/<string:pid>", methods=['POST', 'GET'])
@login_required
def delete(pid):
    post = Patients.query.filter_by(pid=pid).first()
    if not post:
        flash("Booking not found.", "danger")
        return redirect(url_for('main.bookings'))

    # Bug fix #2: ownership check
    if current_user.usertype == "Patient" and post.user_id != current_user.id:
        flash("Unauthorized.", "danger")
        return redirect(url_for('main.bookings'))

    # Bug fix #1: use post.user.email via backref not post.email
    log_action(pid, post.user.email, post.name, "Booking Deleted")
    db.session.delete(post)
    db.session.commit()
    flash("Booking deleted.", "danger")
    return redirect(url_for('main.bookings'))


# ── Search & Audit ─────────────────────────────────────────────────────────────

@main.route('/search', methods=['POST', 'GET'])
@login_required
def search():
    if request.method == "POST":
        query = request.form.get('search')
        if query:
            doctors = Doctors.query.filter(
                or_(
                    Doctors.doctorname.ilike(f'%{query}%'),
                    Doctors.dept.ilike(f'%{query}%')
                )
            ).all()
            return render_template('search_results.html', doctors=doctors, query=query)
        else:
            flash("Please enter a search query.", "warning")
    return redirect(url_for('main.index'))


@main.route('/details')
@login_required
def details():
    posts = Trigr.query.all()
    return render_template('trigers.html', posts=posts)


# ── Doctor Dashboard ───────────────────────────────────────────────────────────

@main.route('/doctor-dashboard')
@login_required
def doctor_dashboard():
    if current_user.usertype != "Doctor":
        return redirect(url_for('main.bookings'))

    doctor = Doctors.query.filter_by(user_id=current_user.id).first()
    if not doctor:
        flash("Doctor profile not found.", "danger")
        return redirect(url_for('main.index'))

    patients = Patients.query.filter_by(dept=doctor.dept).all()
    today_str = date.today().isoformat()  # Bug fix #6

    total_patients    = len(patients)
    today_patients    = len([p for p in patients if p.date == today_str])
    morning_slots     = len([p for p in patients if p.slot == "morning"])
    afternoon_slots   = len([p for p in patients if p.slot == "afternoon"])

    return render_template('doctor_dashboard.html',
                           doctor=doctor,
                           patients=patients,
                           total_patients=total_patients,
                           today_patients=today_patients,
                           morning_slots=morning_slots,
                           afternoon_slots=afternoon_slots)


# ── Admin ──────────────────────────────────────────────────────────────────────

@main.route('/admin')
@admin_required
def admin_panel():
    all_users    = User.query.all()
    all_bookings = Patients.query.order_by(Patients.created_at.desc()).all()
    all_logs     = Trigr.query.order_by(Trigr.tid.desc()).all()
    return render_template('admin.html',
                           all_users=all_users,
                           all_bookings=all_bookings,
                           all_logs=all_logs)


@main.route('/admin/delete-user/<int:uid>', methods=['POST'])
@admin_required
def admin_delete_user(uid):
    if uid == current_user.id:
        flash("Cannot delete your own admin account.", "warning")
        return redirect(url_for('main.admin_panel'))
    user = User.query.get_or_404(uid)
    db.session.delete(user)   # cascade deletes Patients + Doctors via relationship
    db.session.commit()
    flash(f"User '{user.username}' deleted.", "danger")
    return redirect(url_for('main.admin_panel'))


@main.route('/admin/toggle-confirm/<int:pid>', methods=['POST'])
@admin_required
def admin_toggle_confirm(pid):
    booking = Patients.query.get_or_404(pid)
    booking.is_confirmed = not booking.is_confirmed
    db.session.commit()
    state = "confirmed" if booking.is_confirmed else "unconfirmed"
    flash(f"Booking #{pid} {state}.", "info")
    return redirect(url_for('main.admin_panel'))


# ── Analytics ──────────────────────────────────────────────────────────────────

@main.route('/analytics')
@login_required
def analytics():
    if current_user.usertype not in ("Doctor", "Admin"):
        flash("Access restricted to Doctors and Admins.", "danger")
        return redirect(url_for('main.index'))

    if current_user.usertype == "Doctor":
        doctor = Doctors.query.filter_by(user_id=current_user.id).first()
        if not doctor:
            flash("Doctor profile not found.", "danger")
            return redirect(url_for('main.index'))
        all_patients = Patients.query.filter_by(dept=doctor.dept).all()
    else:
        all_patients = Patients.query.all()

    # Counts per department
    dept_counts = {}
    for p in all_patients:
        dept_counts[p.dept] = dept_counts.get(p.dept, 0) + 1

    # Slot distribution
    slot_counts = {"morning": 0, "afternoon": 0, "other": 0}
    for p in all_patients:
        key = p.slot.lower() if p.slot and p.slot.lower() in slot_counts else "other"
        slot_counts[key] += 1

    # Bookings per date
    date_counts = {}
    for p in all_patients:
        date_counts[p.date] = date_counts.get(p.date, 0) + 1
    date_counts = dict(sorted(date_counts.items()))

    total_bookings  = len(all_patients)
    total_confirmed = sum(1 for p in all_patients if p.is_confirmed)

    return render_template('analytics.html',
                           dept_counts=dept_counts,
                           slot_counts=slot_counts,
                           date_counts=date_counts,
                           total_bookings=total_bookings,
                           total_confirmed=total_confirmed)


# ── Context Processor ──────────────────────────────────────────────────────────

@main.app_context_processor
def inject_user():
    return dict(user=current_user)
