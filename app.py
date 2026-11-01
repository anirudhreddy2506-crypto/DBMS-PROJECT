"""
app.py — CineLibrary Flask Application Entry Point (Phase 2)
=============================================================
Main Flask application factory and server startup.

PHASE 1:
  - Database connection integration & teardown
  - /health endpoint to verify DB connectivity
  - Root route with live DB metrics

PHASE 2:
  - Flask-Login integration and session management
  - Session-based CSRF protection across all forms
  - Authentication routes (register, login, logout)
  - Role-based blueprints for Admin, Staff, Customer, and Studio User
  - 403 / 404 custom error pages
"""

from flask import Flask, jsonify, render_template, redirect, url_for
from flask_login import LoginManager, current_user
from config import Config
from db.connection import init_db_extension, query_db
from services.auth_service import load_user_by_id
from services.csrf import init_csrf


def create_app():
    """
    Application Factory Pattern.
    Creates and configures the Flask application.
    """
    app = Flask(__name__)
    app.config.from_object(Config)

    # 1. Database teardown registration (per-request DB connection)
    init_db_extension(app)

    # 2. CSRF Protection
    init_csrf(app)

    # 3. Flask-Login Setup
    login_manager = LoginManager()
    login_manager.login_view = 'auth.login'
    login_manager.login_message = "Please log in to access this page."
    login_manager.login_message_category = "warning"
    login_manager.init_app(app)

    @login_manager.user_loader
    def user_loader(user_id):
        try:
            return load_user_by_id(int(user_id))
        except (ValueError, TypeError):
            return None

    # 4. Custom Error Handlers
    @app.errorhandler(400)
    def bad_request(e):
        return render_template('errors/400.html', error=e), 400

    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html', error=e), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html', error=e), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template('errors/500.html', error=e), 500

    # =========================================================================
    # HEALTH CHECK ENDPOINT (Preserved from Phase 1)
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
    # ROOT ROUTE — CineLibrary Portal & Phase 1 Compatibility
    # =========================================================================
    @app.route('/')
    def index():
        """Welcome landing page showing live library statistics."""
        try:
            film_count = query_db("SELECT COUNT(*) AS cnt FROM films WHERE is_active = TRUE", one=True)['cnt']
            person_count = query_db("SELECT COUNT(*) AS cnt FROM persons", one=True)['cnt']
            copy_count = query_db("SELECT COUNT(*) AS cnt FROM physical_copies", one=True)['cnt']
            featured_films = query_db(
                "SELECT title, release_year, genre, rating, imdb_score FROM films WHERE is_active = TRUE ORDER BY imdb_score DESC LIMIT 6"
            )
            return render_template(
                'index.html',
                film_count=film_count,
                person_count=person_count,
                copy_count=copy_count,
                featured_films=featured_films
            )
        except Exception as e:
            return f"<h1>CineLibrary</h1><p>DB error: {e}</p>", 200

    # =========================================================================
    # BLUEPRINT REGISTRATION (Phase 2 Auth & Dashboards)
    # =========================================================================
    from routes.auth import auth_bp
    app.register_blueprint(auth_bp)

    from routes.admin import admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')

    from routes.staff import staff_bp
    app.register_blueprint(staff_bp, url_prefix='/staff')

    from routes.customer import customer_bp
    app.register_blueprint(customer_bp, url_prefix='/customer')

    from routes.studio import studio_bp
    app.register_blueprint(studio_bp, url_prefix='/studio')

    # Phase 3: Movie catalogue, Contributors & Studios
    from routes.movies import movies_bp
    app.register_blueprint(movies_bp, url_prefix='/movies')

    from routes.contributors import contributors_bp
    app.register_blueprint(contributors_bp, url_prefix='/contributors')

    from routes.studios import studios_bp
    app.register_blueprint(studios_bp, url_prefix='/studios')

    from routes.loans import loans_bp
    app.register_blueprint(loans_bp, url_prefix='/loans')

    from routes.reports import reports_bp
    app.register_blueprint(reports_bp, url_prefix='/reports')

    from routes.digital import digital_bp
    app.register_blueprint(digital_bp, url_prefix='/digital')

    return app


# Create the application instance
app = create_app()

if __name__ == '__main__':
    app.run(
        host='127.0.0.1',
        port=5000,
        debug=app.config['DEBUG']
    )
