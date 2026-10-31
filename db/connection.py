"""
db/connection.py — MySQL Database Connection Manager
=====================================================
Provides a thread-safe MySQL connection for each Flask request.
Uses mysql-connector-python.

CONCEPTS DEMONSTRATED:
- Database connection pooling (connection per request pattern)
- Separation of concerns (db logic separate from app logic)
- Environment-based configuration
"""

import mysql.connector
from mysql.connector import Error
from flask import g, current_app


def get_db():
    """
    Get a database connection for the current Flask request context.
    
    Flask's 'g' object stores data for one request only — each request
    gets its own database connection, which is closed when the request ends.
    
    Returns:
        mysql.connector connection object
    """
    if 'db' not in g:
        try:
            g.db = mysql.connector.connect(
                host=current_app.config['DB_HOST'],
                port=current_app.config['DB_PORT'],
                database=current_app.config['DB_NAME'],
                user=current_app.config['DB_USER'],
                password=current_app.config['DB_PASSWORD'],
                # autocommit=False lets us control transactions manually
                autocommit=False,
                # Use the utf8mb4 charset to support all Unicode characters
                charset='utf8mb4',
                collation='utf8mb4_unicode_ci',
                # Return rows as dictionaries instead of plain tuples
                use_pure=True,
            )
        except Error as e:
            # Re-raise with a clearer message so Flask shows it in debug mode
            raise ConnectionError(f"[CineLibrary] Could not connect to MySQL: {e}")
    return g.db


def close_db(e=None):
    """
    Close the database connection at the end of the request.
    
    Flask calls this automatically because we register it with
    app.teardown_appcontext() in app.py.
    """
    db = g.pop('db', None)
    if db is not None and db.is_connected():
        db.close()


def query_db(sql, args=(), one=False, commit=False):
    """
    Helper function to execute a SQL query and return results as dicts.
    
    CONCEPTS DEMONSTRATED:
    - Parameterized queries (args tuple) prevent SQL injection
    - dictionary=True returns rows as {column: value} dicts
    
    Args:
        sql    (str)  : The SQL query with %s placeholders
        args   (tuple): Values to safely substitute into the query
        one    (bool) : If True, return only the first row
        commit (bool) : If True, commit after executing (for INSERT/UPDATE/DELETE)

    Returns:
        list of dicts, one dict, or None
    """
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, args)
        if commit:
            conn.commit()
            return cursor.lastrowid  # Useful for INSERT operations
        results = cursor.fetchall()
        return (results[0] if results else None) if one else results
    except Error as e:
        if commit:
            conn.rollback()
        raise e
    finally:
        cursor.close()


def init_db_extension(app):
    """
    Register the close_db teardown function with the Flask app.
    Called once from app.py during application startup.
    """
    app.teardown_appcontext(close_db)
