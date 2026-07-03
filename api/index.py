import sys
import os

# Ensure the root directory is on the path so main.attendance_server can be imported
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main.attendance_server import app

# This exposes "app" to Vercel's serverless handler
