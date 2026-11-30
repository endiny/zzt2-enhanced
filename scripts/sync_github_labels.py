"""Create/update this repository's labels without deleting unrelated labels."""
import argparse
import json
import os
import subprocess
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def token():
    value = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if value:
        return value
    result = subprocess.run(['git', '-c', 'credential.helper=manager', '-c',
        'credential.interactive=false', 'credential', 'fill'],
        input='protocol=https\nhost=github.com\n\n', text=True,
        capture_output=True, check=True, cwd=ROOT)
    fields = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    return fields['password']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', default='endiny/zzt2-enhanced')
    args = parser.parse_args()
    auth = token()
    base = 'https://api.github.com/repos/' + args.repository + '/labels'

    def request(method, url, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = Request(url, data=data, method=method, headers={
            'Authorization': 'Bearer ' + auth, 'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'zzt2-label-sync'})
        with urlopen(req, timeout=30) as response:
            return json.load(response)

    existing = {row['name']: row for row in request('GET', base+'?per_page=100')}
    desired = json.loads((ROOT/'.github/labels.json').read_text(encoding='utf-8'))
    created = updated = 0
    for label in desired:
        old = existing.get(label['name'])
        if old is None:
            request('POST', base, label); created += 1
        elif any(old.get(k) != label[k] for k in ('color', 'description')):
            request('PATCH', old['url'], label); updated += 1
    print(json.dumps(dict(created=created, updated=updated, desired=len(desired))))


if __name__ == '__main__':
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f'GitHub label request failed: HTTP {error.code} {error.reason}')
