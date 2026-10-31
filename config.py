"""
config.py — CineLibrary Application Configuration
===================================================
Reads all settings from the .env file using python-dotenv.
Never hardcode secrets here.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file in the project root
load_dotenv()

class Config:
    """Base configuration class for CineLibrary Flask app."""

    # Flask secret key — used for session signing.
    # MUST be changed to a random value in production.
    SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'dev-fallback-key-change-me')

    # MySQL database settings (read from .env)
    DB_HOST     = os.getenv('DB_HOST', 'localhost')
    DB_PORT     = int(os.getenv('DB_PORT', 3306))
    DB_NAME     = os.getenv('DB_NAME', 'cinelibrary')
    DB_USER     = os.getenv('DB_USER', 'root')
    DB_PASSWORD = os.getenv('DB_PASSWORD', '')

    # Debug mode — set to False in production!
    DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() in ('true', '1', 'yes')
