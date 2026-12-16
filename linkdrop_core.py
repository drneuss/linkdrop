"""URL extraction and append-only logging; no GUI dependencies."""
import os
import re
from html.parser import HTMLParser
from pathlib import Path

PREFIX = r'(?:[a-z][a-z0-9+.-]*://|magnet:|mailto:|tel:|urn:)'
URL = re.compile(PREFIX + r'[^\s<>"\x00]+', re.I)
FULL = re.compile(PREFIX + r'[^\r\n\x00]+', re.I)


def from_text(text):
    return URL.findall(text or '')


def from_lines(text):
    return [line for raw in text.splitlines() if (line := raw.strip()) and not line.startswith('#') and FULL.fullmatch(line)]


class Anchors(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            for key, value in attrs:
                if key == 'href' and value and FULL.fullmatch(value):
                    self.links.append(value)


def from_html(text):
    parser = Anchors()
    parser.feed(text or '')
    return parser.links


def decode_bytes(data, encoding='utf-8'):
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        encoding = 'utf-16'
    return data.decode(encoding, errors='replace').rstrip('\x00').lstrip('\ufeff')


def shortcut_url(path):
    if path.suffix.lower() != '.url' or not path.is_file():
        return None
    raw = path.read_bytes()
    try:
        text = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp1252')
    for line in text.splitlines():
        if line.lower().startswith('url='):
            value = line[4:].strip()
            if FULL.fullmatch(value):
                return value
    return None


def append_links(path, links):
    """Append UTF-8 lines, leaving original bytes and duplicates intact."""
    links = list(links)
    if not links:
        return 0
    if any(not FULL.fullmatch(link) for link in links):
        raise ValueError('Invalid or multiline URL')
    data = ('\r\n'.join(links) + '\r\n').encode('utf-8')
    with Path(path).open('a+b') as log:
        log.seek(0, os.SEEK_END)
        if log.tell():
            log.seek(-1, os.SEEK_END)
            if log.read(1) != b'\n':
                data = b'\r\n' + data
        log.write(data)
        log.flush()
        os.fsync(log.fileno())
    return len(links)

# v2: the master log remains authoritative; derived files never replace it.
import json
from urllib.parse import urlsplit
from datetime import datetime, timezone

DEFAULTS = dict(sound=True, flash=True, top=True, opacity=100, actions=False,
                split=True, domains=True, scheme=True, show_session=True,
                show_total=True, total_base=0, geometry=None, rules=[],
                dedup_routing=False)
SERVICES = {'youtube': ('youtube.com','youtu.be'), 'instagram': ('instagram.com',),
            'facebook': ('facebook.com','fb.watch','fb.com'), 'x': ('x.com','twitter.com','t.co'),
            'reddit': ('reddit.com','redd.it'), 'vimeo': ('vimeo.com',),
            'tiktok': ('tiktok.com',), 'linkedin': ('linkedin.com',), 'github': ('github.com',),
            'telegram': ('t.me','telegram.org'), 'google_drive': ('drive.google.com','docs.google.com')}
TYPES = {'images': 'jpg jpeg png gif webp avif svg bmp tif tiff ico heic',
         'video': 'mp4 mkv webm mov avi m4v mpeg mpg ts m3u8 mpd',
         'audio': 'mp3 wav flac ogg opus m4a aac', 'documents': 'pdf doc docx xls xlsx ppt pptx txt epub csv',
         'archives': 'zip rar 7z tar gz bz2 xz iso', 'executables': 'exe msi apk dmg', 'torrents': 'torrent'}
SAFE_NAME = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}\Z')


def utc():
    return datetime.now(timezone.utc).isoformat()


def append_json(path, obj):
    data = (json.dumps(obj, ensure_ascii=False) + '\n').encode('utf-8')
    with Path(path).open('a+b') as f:
        f.seek(0, os.SEEK_END)
        if f.tell():
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b'\n':
                data = b'\n' + data
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def read_settings(path):
    result = DEFAULTS.copy()
    if Path(path).exists():
        with Path(path).open(encoding='utf-8', errors='replace') as f:
            for line in f:
                try:
                    value = json.loads(line)
                    if isinstance(value, dict):
                        result.update({k:v for k,v in value.items() if k in DEFAULTS})
                except ValueError:
                    continue
    return result


def count_links(path):
    if not Path(path).exists():
        return 0
    with Path(path).open(encoding='utf-8-sig', errors='replace') as f:
        return sum(bool(FULL.fullmatch(line.strip())) for line in f)


def parts(url):
    try:
        p = urlsplit(url)
        host = (p.hostname or '').lower().rstrip('.')
        return p.scheme.lower(), host, p.path.rsplit('/',1)[-1].rpartition('.')[2].lower() if '.' in p.path.rsplit('/',1)[-1] else ''
    except ValueError:
        return url.partition(':')[0].lower(), '', ''


def host_matches(host, suffix):
    suffix = suffix.lower().strip().strip('.')
    return bool(suffix and (host == suffix or host.endswith('.'+suffix)))


def validate_rules(rules):
    if not isinstance(rules, list):
        raise ValueError('Rules must be a JSON array.')
    for i, r in enumerate(rules, 1):
        if not isinstance(r, dict):
            raise ValueError(f'Rule {i}: must be an object')
        if not any(r.get(k) for k in ('host','scheme','extension','contains')):
            raise ValueError(f'Rule {i}: at least one matcher is required')
        for k in ('host','scheme','extension','contains','category','action','program'):
            if k in r and not isinstance(r[k], str):
                raise ValueError(f'Rule {i}: {k} must be text')
        if r.get('category') and (not SAFE_NAME.fullmatch(r['category']) or r['category'] in ('con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10)))):
            raise ValueError(f'Rule {i}: invalid category name (lowercase letters, digits, _ or -)')
        action = r.get('action','none')
        if action not in ('none','browser','program'):
            raise ValueError(f'Rule {i}: invalid action')
        if action == 'program':
            program = r.get('program','')
            args = r.get('args',['{url}'])
            if not program or not isinstance(args,list) or not all(isinstance(a,str) for a in args):
                raise ValueError(f'Rule {i}: program and argument array required')
            if not any('{url}' in a for a in args):
                raise ValueError(f'Rule {i}: arguments must contain {{url}}')
        if 'enabled' in r and not isinstance(r['enabled'],bool):
            raise ValueError(f'Rule {i}: enabled must be true or false')
    return rules


def matches(url, r):
    scheme, host, ext = parts(url)
    return (r.get('enabled',True) and
            (not r.get('host') or host_matches(host,r['host'])) and
            (not r.get('scheme') or scheme == r['scheme'].lower()) and
            (not r.get('extension') or ext == r['extension'].lower().lstrip('.')) and
            (not r.get('contains') or r['contains'] in url))


def classify(url, settings):
    scheme, host, ext = parts(url)
    cats = set()
    if settings.get('scheme'):
        # Windows-safe names even for an unfamiliar scheme.
        safe_scheme = re.sub(r'[^a-z0-9_-]', '_', scheme)[:60]
        if SAFE_NAME.fullmatch(safe_scheme):
            cats.add('scheme_'+safe_scheme if safe_scheme in ('con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10))) else safe_scheme)
    if settings.get('split'):
        if scheme in ('http','https','ftp','file'):
            found = [k for k,v in TYPES.items() if ext in v.split()]
            cats.update(found or ['web_pages' if scheme in ('http','https') else 'other_files'])
    if settings.get('domains'):
        for category, hosts in SERVICES.items():
            if any(host_matches(host,h) for h in hosts):
                cats.add(category)
    action = None
    for rule in settings.get('rules',[]):
        if matches(url,rule):
            if rule.get('category'):
                cats.add(rule['category'])
            if action is None and rule.get('action','none') != 'none':
                action = rule
    return sorted(cats), action


def record(base, urls, settings):
    """Commit the master first. Report derived-log failures without resaving master."""
    base = Path(base)
    urls = list(urls)
    grouped = {}
    actions = []
    errors = []
    seen = set()
    if settings.get('dedup_routing') and (base/'links.txt').exists():
        with (base/'links.txt').open(encoding='utf-8-sig',errors='strict') as f:
            seen.update(line.strip() for line in f if FULL.fullmatch(line.strip()))
    for url in urls:
        if settings.get('dedup_routing') and url in seen:
            continue
        seen.add(url)
        cats, action = classify(url,settings)
        for cat in cats:
            grouped.setdefault(cat,[]).append(url)
        if settings.get('actions') and action:
            actions.append((url,action))
    n = append_links(base/'links.txt', urls)
    if grouped:
        try:
            (base/'categories').mkdir(exist_ok=True)
        except OSError as e:
            return n, [], [str(e)]
        for cat, links in grouped.items():
            try:
                append_links(base/'categories'/f'{cat}.txt',links)
            except OSError as e:
                errors.append(f'{cat}: {e}')
    return n, actions, errors


def recent_links(path, n=250):
    from collections import deque
    if not Path(path).exists():
        return []
    with Path(path).open(encoding='utf-8-sig', errors='replace') as f:
        return list(deque((line.strip() for line in f if FULL.fullmatch(line.strip())), maxlen=n))
