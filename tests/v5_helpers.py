"""Decode the recipient payload independently of the rendering implementation."""
import json
import re

def payload(html):
    if isinstance(html, bytes):
        html=html.decode()
    return json.loads(re.search(r'<script id="chart-data" type="application/json">(.*?)</script>',html,re.S)[1])

def participation(html):
    return payload(html)['participation']

def rows(html):
    p=participation(html)
    return p['history']+p['children']
