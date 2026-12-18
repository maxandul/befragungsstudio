"""Offline exchange format. No model calls; private source mapping never leaves the app."""
from __future__ import annotations
import hashlib
import json
import re
from core import aggregate, oe_leaders, respondent_dimensions

def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def collect(sources, wave, dimension='', unit='', path=(), canonicals=None, minimum=1, exclude_leaders=True):
    path = [tuple(pair) for pair in path]
    records, questions, mappings, aliases, _, exclusions = sources
    records = [r for r in records if r['wave']==wave]
    # Reuse report validation (conflicting dimensions, linked duplicate questions).
    dimensions = respondent_dimensions(records, mappings, aliases)
    rows, _ = aggregate(records, questions, mappings, aliases, dimension, unit,
                        exclusions, path, exclude_leaders=exclude_leaders, dimensions=dimensions)
    allowed = {r['canonical'] for r in rows if r['wave']==wave and r['type']=='text' and r['n']>=minimum}
    if canonicals is not None:
        allowed &= set(canonicals)
    leaders = oe_leaders(records, mappings, aliases, dimension, unit, path, dimensions) if exclude_leaders else set()
    output = []
    for r in records:
        q = questions[r['source']]
        dims = dimensions[(wave, r['feedback'])]
        value = r['answer'].strip()
        if (r['wave'] != wave or q['canonical'] not in allowed or not q['include']
                or q['type']!='text' or (r['source'], wave) in exclusions
                or (wave, r['feedback']) in leaders or not value or value in q['missing'].splitlines()
                or (dimension and dims.get(dimension)!=unit)
                or (path and not all(dims.get(d)==u for d,u in path))):
            continue
        output.append(dict(key=[wave,r['feedback'],r['source']], canonical=q['canonical'],
                           label=q['label'], wording=r['raw'].get('Question') or q['label'], text=value))
    return sorted(output, key=lambda r: r['key'])


def redact(text):
    text = re.sub(r'\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b', '[E-Mail entfernt]', text)
    # Conservative suggestion only. Names, incidents and indirect identification need human review.
    return re.sub(r'(?<!\w)(?:\+41|0041|0)[\s().-]*\d(?:[\s().-]*\d){8}(?!\d)', '[Telefon entfernt]', text)
