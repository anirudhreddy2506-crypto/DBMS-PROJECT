"""
app.py — CineLibrary Flask Application Entry Point (Phase 1)
=============================================================
This is the main Flask application file.

PHASE 1 implements:
  - Flask app factory with configuration
  - Database connection integration
  - A /health endpoint to verify DB connectivity
  - Placeholder blueprint registration (routes added in later phases)

How Flask works:
  - Flask() creates the web application object
  - app.config loads settings from config.py
  - Blueprints are modular route groups (one per feature area)
  - The database connection is opened per request and closed at the end
"""

from flask import Flask, jsonify, render_template
from config import Config
from db.connection import init_db_extension, query_db


def create_app():
    """
    Application Factory Pattern.
    
    Creates and configures the Flask application.
    Using a factory function (instead of creating the app at module level)
    makes it easier to test and to create multiple instances.
    """
    app = Flask(__name__)
    app.config.from_object(Config)

    # Register the database teardown function
    # This ensures DB connections are closed at the end of every request
    init_db_extension(app)

    # =========================================================================
    # HEALTH CHECK ENDPOINT
    # Tests that Flask is running AND the database is reachable
    # =========================================================================
    @app.route('/health')
    def health_check():
        try:
            result = query_db("SELECT VERSION() AS version", one=True)
            return jsonify({
                'status': 'ok',
                'database': 'connected',
                'mysql_version': result['version'],
                'database_name': app.config['DB_NAME']
            })
        except Exception as e:
            return jsonify({
                'status': 'error',
                'message': str(e)
            }), 500

    # =========================================================================
    # PHASE 1 ROOT ROUTE — simple welcome page
    # =========================================================================
    @app.route('/')
    def index():
        """Temporary root route for Phase 1 testing."""
        try:
            # Test a real database query
            film_count = query_db("SELECT COUNT(*) AS cnt FROM films", one=True)
            person_count = query_db("SELECT COUNT(*) AS cnt FROM persons", one=True)
            copy_count = query_db("SELECT COUNT(*) AS cnt FROM physical_copies", one=True)
            return render_template('phase1_test.html',
                film_count=film_count['cnt'],
                person_count=person_count['cnt'],
                copy_count=copy_count['cnt'])
        except Exception as e:
            return f"<h1>CineLibrary Phase 1</h1><p>DB not yet seeded or error: {e}</p>", 200

    # =========================================================================
    # BLUEPRINT REGISTRATION (stubs — to be filled in future phases)
    # =========================================================================
    # Phase 2: Auth routes
    try:
        from routes.auth import auth_bp
        app.register_blueprint(auth_bp)
    except ImportError:
        pass

    # Phase 2: Admin routes
    try:
        from routes.admin import admin_bp
        app.register_blueprint(admin_bp, url_prefix='/admin')
    except ImportError:
        pass

    # Phase 2: Staff routes
    try:
        from routes.staff import staff_bp
        app.register_blueprint(staff_bp, url_prefix='/staff')
    except ImportError:
        pass

    # Phase 2: Customer routes
    try:
        from routes.customer import customer_bp
        app.register_blueprint(customer_bp, url_prefix='/customer')
    except ImportError:
        pass

    # Phase 2: Studio routes
    try:
        from routes.studio import studio_bp
        app.register_blueprint(studio_bp, url_prefix='/studio')
    except ImportError:
        pass

    # Phase 3: Movie catalogue routes
    try:
        from routes.movies import movies_bp
        app.register_blueprint(movies_bp, url_prefix='/movies')
    except ImportError:
        pass

    # Phase 4: Loan/borrowing routes
    try:
        from routes.loans import loans_bp
        app.register_blueprint(loans_bp, url_prefix='/loans')
    except ImportError:
        pass

    # Phase 6: Reports routes
    try:
        from routes.reports import reports_bp
        app.register_blueprint(reports_bp, url_prefix='/reports')
    except ImportError:
        pass

    return app


# Create the application instance
app = create_app()

if __name__ == '__main__':
    # Run Flask development server
    # debug=True enables auto-reload on code changes
    # host='0.0.0.0' makes it accessible from your local network (optional)
    app.run(
        host='127.0.0.1',
        port=5000,
        debug=app.config['DEBUG']
    )
