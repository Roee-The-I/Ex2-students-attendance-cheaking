"""Backward-compatible entry point for the original EX2.py launch command.

Run this file directly, or use ``app.py`` and the ``app`` object with a WSGI server.
The application implementation is split across the modules in this project.
"""

from classroom.app_factory import create_app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
