"""Standalone offline checker shipped as pruefen.py."""
import json
from pathlib import Path


def unique(pairs):
    obj=dict(pairs)
    if len(obj)!=len(pairs):
        raise ValueError('Doppelte ID')
    return obj


def pack(folder):
    job=json.loads((folder/'auftrag.json').read_text(encoding='utf-8'))
    result=dict(job['uebernehmen'])
    if any(v not in job['werte'] for v in result.values()):
        raise ValueError('Ungültige Vorbewertung')
    for name,keys in job['pakete'].items():
        path=folder/'fertig'/name
        if not path.is_file():
            raise ValueError('Nächstes offenes Paket: '+name)
        values=json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)
        if not isinstance(values,dict) or set(keys)!=values.keys():
            raise ValueError(name+': IDs stimmen nicht überein.')
        rows=json.loads((folder/'pakete'/name).read_text(encoding='utf-8'))
        for k,v in values.items():
            allowed=job['werte'] if rows[k]['art']=='Rückmeldung' else job['zusammenfassung']
            if v not in allowed or k in result:
                raise ValueError(name+': Bewertung oder ID ungültig: '+k)
            result[k]=v
    target=folder/Path(job['datei']).name
    target.write_text(json.dumps(dict(kennung=job['kennung'],bewertungen=result),
                                 ensure_ascii=False,indent=2),encoding='utf-8')
    return target


if __name__=='__main__':
    print(pack(Path(__file__).resolve().parent).name)
