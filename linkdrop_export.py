"""Non-destructive session indexing, filtering and text export (standard library)."""
import codecs
import json
import os
import re
from collections import Counter
from pathlib import Path
from uuid import uuid4
from linkdrop_core import FULL, append_json, classify, parts, utc, DEFAULTS, host_matches

JOURNAL = 'linkdrop_sessions.jsonl'


def read_master(path):
    path = Path(path)
    if not path.exists():
        return []
    with path.open(encoding='utf-8-sig', errors='strict') as f:
        return [line.strip() for line in f if FULL.fullmatch(line.strip())]


def new_session(base):
    session = uuid4().hex
    append_json(Path(base)/JOURNAL, {'kind':'session','id':session,'time':utc()})
    return session


def index_batch(base, session, start, urls, source):
    append_json(Path(base)/JOURNAL, {'kind':'batch','id':session,'start':start,
                'urls':list(urls),'source':source,'time':utc()})


def load_records(base):
    """Index exact master occurrences. Invalid/missing journal entries stay unassigned."""
    base = Path(base)
    urls = read_master(base/'links.txt')
    records = [{'url':u,'session':None,'source':'unassigned'} for u in urls]
    sessions = {}
    warnings = 0
    journal = base/JOURNAL
    if journal.exists():
        with journal.open(encoding='utf-8', errors='replace') as f:
            for line in f:
                try:
                    event = json.loads(line)
                    sid = event['id']
                    if not isinstance(sid,str): raise ValueError('Invalid session')
                    if event['kind']=='session':
                        sessions[sid] = str(event['time'])
                    elif event['kind']=='batch':
                        start, batch = event['start'], event['urls']
                        if not isinstance(start,int) or start < 0 or not isinstance(batch,list) or not batch or urls[start:start+len(batch)]!=batch or sid not in sessions:
                            raise ValueError('Journal does not match master')
                        if any(r['session'] is not None for r in records[start:start+len(batch)]):
                            raise ValueError('Overlapping batch')
                        for i in range(start,start+len(batch)):
                            records[i].update(session=sid, source=event.get('source','unknown'))
                    else: raise ValueError('Unknown event')
                except (ValueError,TypeError,KeyError): warnings+=1
    return records,sessions,warnings


def filter_records(records, settings, session='*', category='', scheme='', host='', extension='', syntax='', regex=False, case_sensitive=False, source='*'):
    # Classification for export is independent of automatic splitting preferences.
    cfg = dict(DEFAULTS, rules=settings.get('rules',[]), scheme=True, split=True, domains=True)
    pattern = re.compile(syntax, 0 if case_sensitive else re.I) if regex and syntax else None
    needle = syntax if case_sensitive else syntax.casefold()
    results=[]
    for r in records:
        u=r['url']
        if session!='*' and r['session'] != (None if session=='unassigned' else session): continue
        if source!='*' and r['source']!=source: continue
        proto, hostname, ext=parts(u)
        if category and category not in classify(u,cfg)[0]: continue
        if scheme and proto!=scheme.lower().rstrip(':'): continue
        if host and not host_matches(hostname,host): continue
        if extension and ext!=extension.lower().lstrip('.'): continue
        if syntax:
            if pattern is not None:
                if not pattern.search(u): continue
            elif needle not in (u if case_sensitive else u.casefold()): continue
        results.append(u)
    return results


def deduplicate(urls, mode='keep'):
    """Compare literal URL strings; never normalize query strings or case."""
    if mode=='keep': return list(urls)
    if mode=='unique': return list(dict.fromkeys(urls))
    if mode=='singletons':
        counts=Counter(urls)
        return [u for u in urls if counts[u]==1]
    raise ValueError('Unknown deduplication mode')


def same_path(a,b):
    a,b=Path(a),Path(b)
    if os.path.normcase(str(a.resolve()))==os.path.normcase(str(b.resolve())): return True
    try: return a.samefile(b)
    except OSError: return False


def validate_destination(path, base):
    path=Path(path)
    for name in ('links.txt',JOURNAL,'linkdrop_settings.jsonl','actions.jsonl','.linkdrop.lock'):
        if same_path(path,Path(base)/name): raise ValueError('Choose a destination other than an internal master, journal or settings file.')
    if path.suffix.lower()!='.txt': raise ValueError('Choose a .txt destination.')
    return path


def export_new(path,urls):
    """Exclusive creation: never replace an existing file."""
    urls=list(urls)
    if not urls: return 0
    data=encode_lines(urls,'utf-8','\r\n')
    with Path(path).open('xb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    return len(urls)


def encode_lines(urls,encoding,newline):
    if any(not FULL.fullmatch(u) for u in urls): raise ValueError('Invalid or multiline URL')
    return (newline.join(urls)+newline).encode(encoding)


def export_append(path,urls,skip_existing=False):
    """Append to an existing UTF-8/UTF-16 text file, preserving original bytes."""
    urls=list(urls)
    if not urls: return 0
    with Path(path).open('r+b') as f:
        raw=f.read()
        if raw.startswith((codecs.BOM_UTF32_LE,codecs.BOM_UTF32_BE)):
            raise ValueError('UTF-32 destination is unsupported.')
        if raw.startswith(codecs.BOM_UTF16_LE): enc,body='utf-16-le',raw[2:]
        elif raw.startswith(codecs.BOM_UTF16_BE): enc,body='utf-16-be',raw[2:]
        elif raw.startswith(codecs.BOM_UTF8): enc,body='utf-8',raw[3:]
        else: enc,body='utf-8',raw
        text=body.decode(enc,errors='strict')
        if '\x00' in text: raise ValueError('Destination is not a supported text file.')
        if skip_existing:
            existing=set(text.splitlines())
            urls=[u for u in urls if u not in existing]
        if not urls: return 0
        newline='\r\n' if '\r\n' in text or '\n' not in text else '\n'
        prefix=newline.encode(enc) if text and not text.endswith(('\n','\r')) else b''
        data=prefix+encode_lines(urls,enc,newline)
        f.seek(0,os.SEEK_END); f.write(data); f.flush(); os.fsync(f.fileno())
    return len(urls)
