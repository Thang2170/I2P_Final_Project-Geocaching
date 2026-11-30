"""Vercel runs this file (owner: A). It only imports the Flask app from app.py.

Vercel sends every request here (see vercel.json). The settings come from Vercel's
environment variables: DATABASE_URL (Neon), SECRET_KEY, CLOUDINARY_URL, ORS_API_KEY, ADMIN_USERS.
See DEPLOY_VERCEL.md.
"""

import os
import sys

# app.py and the other modules sit one folder up, in the project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app  # noqa: E402,F401  (Vercel looks for the name "app")
