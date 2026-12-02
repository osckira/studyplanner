from app import create_app

# Objek WSGI standar untuk Gunicorn, uWSGI, dan PythonAnywhere
application = create_app()
