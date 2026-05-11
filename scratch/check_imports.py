import sys
import os

# Add Backend to path
sys.path.append(os.path.abspath(os.path.join(os.getcwd(), "..")))

try:
    from app.main import app
    print("Backend imports successful.")
except Exception as e:
    import traceback
    traceback.print_exc()
    sys.exit(1)
