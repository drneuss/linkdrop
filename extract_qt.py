from pathlib import Path
from linkdrop_core import from_text, from_lines, from_html, decode_bytes, shortcut_url

def extract(mime):
    """Select one representation of each drop, not all redundant MIME formats."""
    if mime is None:
        return []
    # Prefer literal URI-list bytes, avoiding unnecessary Qt URL normalisation.
    if mime.hasFormat('text/uri-list'):
        lines = from_lines(decode_bytes(bytes(mime.data('text/uri-list'))))
        if lines:
            if mime.hasUrls():
                urls = mime.urls()
                if len(urls) == len(lines):
                    for i, url in enumerate(urls):
                        if url.isLocalFile():
                            lines[i] = shortcut_url(Path(url.toLocalFile())) or lines[i]
            return lines
    for fmt, encoding in [('UniformResourceLocatorW','utf-16-le'), ('UniformResourceLocator','cp1252'), ('text/x-moz-url-data','utf-16-le'), ('text/x-moz-url','utf-16-le')]:
        for name in (fmt, f'application/x-qt-windows-mime;value="{fmt}"'):
            if mime.hasFormat(name):
                raw = bytes(mime.data(name))
                if fmt.startswith('text/x-moz') and b'\x00' not in raw:
                    encoding = 'utf-8'
                text = decode_bytes(raw, encoding)
                if fmt == 'text/x-moz-url':
                    text = '\n'.join(text.splitlines()[::2])
                links = from_lines(text) or from_text(text)
                if links:
                    return links
    if mime.hasUrls():
        links = []
        for url in mime.urls():
            value = shortcut_url(Path(url.toLocalFile())) if url.isLocalFile() else None
            links.extend(from_lines(value or bytes(url.toEncoded()).decode('ascii', 'replace')))
        if links:
            return links
    if mime.hasHtml():
        links = from_html(mime.html())
        if links:
            return links
    if mime.hasText():
        return from_text(mime.text())
    return []


