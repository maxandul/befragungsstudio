"""Wave context and size limits for offline analysis."""
from collections import defaultdict
import json

MAX_ANSWERS = 50
MAX_CHARS = 24000
BATCH_SIZES = {
    'small': ('Klein', 50, 24000),
    'standard': ('Standard', 150, 60000),
    'large': ('Gross', 250, 100000),
}


def batch_limits(batch_size):
    if batch_size not in BATCH_SIZES:
        raise ValueError('Bitte eine vorhandene Paketgrösse wählen.')
    # Keep the historic limits for existing jobs and compatibility with callers.
    return (MAX_ANSWERS, MAX_CHARS) if batch_size=='small' else BATCH_SIZES[batch_size][1:]

def contextual_records(sources, **selection):
    """Include linked scale wording, never individual scale values or respondent metadata."""
    from text_analysis import collect
    records=collect(sources,**selection)
    originals,questions,*_=sources
    parents={q['canonical']:q for q in questions.values() if q['type']!='text'}
    wordings=defaultdict(set)
    for r in originals:
        q=questions[r['source']]
        if r['wave']==selection['wave'] and q['canonical'] in parents:
            wording=str(r['raw'].get('Question','')).strip()
            if wording:wordings[q['canonical']].add(wording)
    for r in records:
        parent=questions[r['key'][2]].get('text_parent','')
        if parent in parents:
            context=' / '.join(sorted(wordings[parent])) or parents[parent]['label']
            r['wording']='Zugehörige Skalenfrage:\n'+context+'\n\nFreitextfrage:\n'+r['wording']
    return records


def batches(records, batch_size='small'):
    """Bound both count and input length; never truncate or split a source silently."""
    max_answers,max_chars=batch_limits(batch_size)
    groups=defaultdict(list)
    for r in records:
        groups[r['canonical']].append(r)
    output=[]
    for canonical,items in groups.items():
        chunk=[];size=0
        for r in items:
            cost=len(json.dumps({'id':r['id'],'text':r['export_text']},ensure_ascii=False))+2
            if cost>max_chars:
                raise ValueError('Eine Antwort überschreitet die Paketgrösse. Bitte den Exporttext prüfen.')
            if chunk and (len(chunk)>=max_answers or size+cost>max_chars):
                output.append((canonical,chunk));chunk=[];size=0
            chunk.append(r);size+=cost
        if chunk:
            output.append((canonical,chunk))
    return output
