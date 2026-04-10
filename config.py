import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'you-will-never-guess'

    basedir = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = (os.environ.get('DATABASE_URL') or
                               'sqlite:///' + os.path.join(basedir, 'pdbms.db'))
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # SMTP Mail settings
    MAIL_SERVER   = os.environ.get('MAIL_SERVER')   or 'smtp.gmail.com'
    MAIL_PORT     = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS  = True        # use TLS on port 587 (safer than SSL on 465)
    MAIL_USE_SSL  = False
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME') or ''   # set via env var
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD') or ''   # set via env var
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_USERNAME') or 'noreply@hospital.com'
