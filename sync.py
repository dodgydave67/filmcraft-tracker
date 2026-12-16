"""Build a public, read-only FilmCraft audit snapshot using the GitHub CLI."""
import csv
import json
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REGISTER = ROOT / 'FilmCraft-tracker-register.csv'
REPO = 'https://github.com/storytold/filmcraft'
TASK = re.compile(r'^\s*(?:[-+*]|\d+[.)])\s+\[([ xX])\]\s*[*_\x60\[]*([DF]\d{2,})\b(.*)$', re.I)
PR = re.compile(r'(?:https://github\.com/storytold/filmcraft/pull/|\bPR\s*#)(\d+)\b', re.I)
FIELDS = 'number title state isDraft updatedAt url'
ISSUE = """number title state updatedAt body
  timelineItems(last:50,itemTypes:[CROSS_REFERENCED_EVENT,CONNECTED_EVENT]){
    nodes{
      ... on CrossReferencedEvent{source{... on PullRequest{FIELDS}}}
      ... on ConnectedEvent{subject{... on PullRequest{FIELDS}}}
    }
  }""".replace('FIELDS', FIELDS)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(url, kind):
    m = re.fullmatch(re.escape(REPO) + '/' + kind + r'/(\d+)', url)
    return int(m[1]) if m else None


def register():
    with REGISTER.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    ids = [r['ID'] for r in rows]
    expected = {f'{p}{n:02d}' for p, count in [('D',72),('F',32)] for n in range(1,count+1)}
    require(set(ids) == expected and len(rows) == len(expected), 'Unexpected register IDs')
    require(all(number(r['Audit tracker'],'issues') for r in rows), 'Invalid audit issue URL')
    return {r['ID']: r for r in rows}


def query(fields):
    graphql = 'query {repository(owner:"storytold",name:"filmcraft"){' + '\n'.join(fields) + '}}'
    for attempt in range(3):
        try:
            out = subprocess.check_output(['gh','api','graphql','-f','query='+graphql], timeout=50)
            result = json.loads(out)
            require(not result.get('errors'), 'Incomplete GitHub query')
            return result['data']['repository']
        except (subprocess.SubprocessError, ValueError, KeyError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt+1))


def tasks(body):
    fence = None
    for line in re.sub(r'<!--.*?-->', '', body, flags=re.S).splitlines():
        code = re.match(r'^\s*(\x60{3,}|~{3,})', line)
        if code:
            if not fence:
                fence = code[1]
            elif code[1].startswith(fence):
                fence = None
            continue
        m = TASK.match(line) if not fence else None
        if m:
            yield m[2].upper(), m[1].lower() == 'x', m[3]


def parse(rows, issues):
    found = {}
    notes = []
    for issue in issues:
        n = issue['number']
        for key, checked, line in tasks(issue['body']):
            require(key in rows, f'Unregistered check {key} in #{n}')
            require(key not in found, f'Duplicate check {key} in #{n}')
            r = rows[key]
            if number(r['Audit tracker'],'issues') != n:
                notes.append(f'{key} moved to #{n}')
            normal = ' '.join(line.casefold().split())
            if any(' '.join(r[field].casefold().split()) not in normal
                   for field in ('Scenario', 'Proposed check')):
                notes.append(f'{key} wording changed in #{n}')
            if r['Adobe starting point'] not in line:
                notes.append(f'{key} source changed in #{n}')
            found[key] = (n,checked,line)
    missing = sorted(set(rows)-set(found))
    require(not missing,'Missing check IDs: '+', '.join(missing))
    return found,notes


def direct_links(line):
    return {int(n) for n in PR.findall(line)}


def status(checked, line, links):
    if checked:
        return 'Completed'
    if any(p['state']=='OPEN' and not p['isDraft'] for p in links):
        return 'In review'
    if any(p['state']=='OPEN' for p in links) or re.search(r'(?:\[\s*in progress\s*\]|status\s*:\s*in progress\b)',line,re.I):
        return 'In progress'
    if any(p['state']=='MERGED' for p in links):
        return 'Awaiting verification'
    return 'Outstanding'


def timeline(issue):
    for event in issue['timelineItems']['nodes']:
        p = (event or {}).get('source') or (event or {}).get('subject')
        if p and number(p.get('url',''),'pull') == p.get('number') and p.get('number'):
            yield p


def snapshot(rows):
    numbers = sorted({number(r['Audit tracker'],'issues') for r in rows.values()})
    fields = [f'i{n}:issue(number:{n}){{{ISSUE}}}' for n in numbers]
    result = query(fields)
    issues = [result[f'i{n}'] for n in numbers]
    for n,issue in zip(numbers,issues):
        require(issue and issue['number']==n, f'Cannot read audit issue #{n}')
    found,notes = parse(rows,issues)
    parents = {}
    pulls = {}
    for issue in issues:
        n = issue['number']
        info = {k:issue[k] for k in ('number','title','state','updatedAt')}
        info['prs'] = []
        for p in timeline(issue):
            pulls[p['number']] = p
            if p['number'] not in info['prs']:
                info['prs'].append(p['number'])
        parents[n] = info

    linked = {}
    related = {}
    for key,(n,done,line) in found.items():
        linked[key] = direct_links(line)
        # A reference to the entire tracker does not assign its PR to every row.
        for pr in parents[n]['prs']:
            if re.search(r'\b'+key+r'\b',pulls[pr]['title'],re.I):
                linked[key].add(pr)
        context = number(rows[key]['Related work'],'pull')
        related[key] = {context} - linked[key] if context else set()
    need = set().union(*linked.values(),*related.values()) - pulls.keys()
    require(len(need)<=100, 'Unexpected number of PR references')
    if need:
        extra = query([f'p{n}:pullRequest(number:{n}){{{FIELDS}}}' for n in sorted(need)])
        for n in need:
            p = extra[f'p{n}']
            require(p and p['number']==n, f'Unable to resolve PR #{n}')
            pulls[n] = p
    checks = {}
    for key,(n,done,line) in found.items():
        refs = sorted(linked[key])
        checks[key] = dict(issue=n, checked=done, status=status(done,line,[pulls[p] for p in refs]),
                           prs=refs, related=sorted(related[key]))
    now = datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')
    return dict(version=1,syncedAt=now,checks=checks,issues=parents,pulls=pulls,notes=notes)


if __name__ == '__main__':
    rows = register()
    data = snapshot(rows)
    dest = ROOT/'progress.json'
    tmp = dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    tmp.replace(dest)
    print(f"Verified {len(data['checks'])} checks across {len(data['issues'])} issues. "
          f"{sum(c['checked'] for c in data['checks'].values())} checked, {len(data['pulls'])} linked PRs.")
    for note in data['notes']:
        print('::warning::'+note)

