"""Attach a single deferred tag to public HTML, never to machine responses."""
from html import escape
import re


def instrument(html, kind='', resource_id='', resource_name=''):
    binary = isinstance(html, bytes)
    text = html.decode('utf-8') if binary else html
    if 'src="/ci-analytics.js"' in text:
        return html
    attrs = ''
    if kind in ('api', 'dataset') and resource_id and resource_name:
        attrs = (f' data-kind="{kind}" data-id="{escape(str(resource_id), quote=True)}"'
                 f' data-name="{escape(str(resource_name), quote=True)}"')
    tag = f'<script defer src="/ci-analytics.js"{attrs}></script>'
    # Preserve early charset declarations, existing preloads and structured data.
    output = re.sub(r'</head\s*>', lambda m: tag + m[0], text, count=1, flags=re.I)
    return output.encode('utf-8') if binary else output
