from app import create_app, db
from app.models import User, Patients, Doctors, Trigr

app = create_app()

if __name__ == '__main__':
    app.run(debug=True)
