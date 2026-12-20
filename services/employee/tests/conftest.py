import os
import sys
from pathlib import Path

# Rend le paquet `app` du service importable et fixe une configuration de test sans secret réel.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production-0123456789")
os.environ.setdefault("INTERNAL_API_KEY", "test-internal-key")
