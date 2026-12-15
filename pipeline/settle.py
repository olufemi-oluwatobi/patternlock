"""Post final scores to the Patternlock API, which settles insights and Golden Slips.

Usage:
  python3 pipeline/settle.py results.json --api https://patternlock.example --token $INGEST_TOKEN

results.json: [{"ext_id": "E0|2026-12-20|Arsenal|Man United", "home_score": 2, "away_score": 1}, ...]
ext_id = "<div>|<date>|<home>|<away>" with the archive team names, as publish.py makes it.
Production needs a licensed scores feed to fill results.json automatically; until then an admin can enter
missed games in the admin console's Results queue.
"""
import argparse, json, os, urllib.request


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('results')
    ap.add_argument('--api', default=os.environ.get('PATTERNLOCK_API', 'http://localhost:8787'))
    ap.add_argument('--token', default=os.environ.get('INGEST_TOKEN', ''))
    a = ap.parse_args()
    rows = json.load(open(a.results))
    body = {'results': [{**r, 'source': r.get('source', 'feed')} for r in rows]}
    req = urllib.request.Request(a.api.rstrip('/') + '/api/admin/results', data=json.dumps(body).encode(), method='POST',
                                 headers={'content-type': 'application/json', 'authorization': 'Bearer ' + a.token})
    print(urllib.request.urlopen(req).read().decode())


if __name__ == '__main__':
    main()
