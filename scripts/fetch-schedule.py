# Refreshes data/schedule.json from Lake Michigan College's public class schedule (Civitas Learning).
# Runs nightly from .github/workflows/refresh-schedule.yml. No keys or secrets are needed.
# The program pages read data/schedule.json to show a course's sections in the sequence guide.
import datetime, io, json, os, sys, urllib.request
import pyarrow.parquet as pq

SITE = os.environ.get('SCHEDULE_SITE', 'https://lakemichigancollege.courses.civitaslearning.com')
req = urllib.request.Request(SITE + '/section.parquet', headers={'User-Agent': 'LMC-program-site-schedule-refresh'})
with urllib.request.urlopen(req, timeout=60) as r:
    raw = r.read()
rows = pq.read_table(io.BytesIO(raw)).to_pylist()
if not rows:
    sys.exit('The schedule file was empty; keeping the last saved data/schedule.json.')

def s(v):
    return v if isinstance(v, str) else ('' if v is None else str(v))

def iso(mdY):
    m, d, y = mdY.strip().split('/')
    return f'{y}-{int(m):02d}-{int(d):02d}'

terms, courses = {}, {}
for r in rows:
    tid = s(r.get('term_id'))
    t = terms.setdefault(tid, {'id': tid, 'name': s(r.get('semester_name')), 'start': '9999-12-31', 'end': '0000-01-01'})
    md = s(r.get('meeting_dates'))
    if ' - ' in md:
        try:
            a, b = md.split(' - ')
            t['start'] = min(t['start'], iso(a)); t['end'] = max(t['end'], iso(b))
        except ValueError:
            pass
    days = s(r.get('days_of_week')).strip('{}').replace(',', '')
    # [term, days (MTWRF), start, end, modality, campus, building, room, CRN]
    courses.setdefault(s(r.get('course_id')).strip(), []).append([
        tid, days, s(r.get('start_time')), s(r.get('end_time')), s(r.get('modality')),
        s(r.get('campus')), s(r.get('building')), s(r.get('room')), s(r.get('section_id'))])

out = {'updated': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
       'source': SITE, 'terms': sorted(terms.values(), key=lambda t: t['start']), 'courses': courses}
os.makedirs('data', exist_ok=True)
with open('data/schedule.json', 'w') as f:
    json.dump(out, f, separators=(',', ':'))
print(f"Saved {len(rows)} sections in {len(courses)} courses for {', '.join(t['name'] for t in out['terms'])}.")
