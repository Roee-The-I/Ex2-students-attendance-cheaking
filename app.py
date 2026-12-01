"""Primary WSGI entry point for platforms such as Gunicorn."""

from classroom.app_factory import create_app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
