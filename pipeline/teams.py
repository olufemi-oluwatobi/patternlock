"""List the team codes per league, for writing fixtures and results.   python3 pipeline/teams.py [E0]"""
import sys
from common import codes, LEAGUE
A, _ = codes()
for div in (sys.argv[1:] or sorted(A)):
    print(f'{div} ({LEAGUE.get(div, div)}):', ', '.join(f'{k}={v}' for k, v in sorted(A[div].items())))
