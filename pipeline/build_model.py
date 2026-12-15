"""Rebuild the model's data (history_plus.pkl) from the match archive plus the league CSVs.
Run once after cloning, and again after adding results. Downloads the archive the first time (about 40 MB).
Takes 3 to 10 minutes.   python3 pipeline/build_model.py
"""
import os, subprocess, sys
from common import MODEL
subprocess.run([sys.executable, 'build_recent.py'], cwd=MODEL, check=True)
print('model data ready:', os.path.join(MODEL, 'history_plus.pkl'))
