import json
import sqlite3
import unittest
from io import BytesIO
from zipfile import ZipFile

from freetext_bottom_up import Graph, blank, coding_hash, digest, encode, verify
from freetext_bu_exchange import import_version
from freetext_bu_supplement import subset
from freetext_store import install


def complete(manifest, source, sid):
    data = blank(manifest)
    data['aussagen'][sid] = dict(quelle=source, text='Gut', art='Rückmeldung',
                                 fuehrung='', pruefung='', grund='', bewertung='Positiv')
    data['ausgelassen'] = {k:'ausstehend' for k in manifest['quellen'] if k != source}
    data['codierung_hash'] = coding_hash(data)
    graph = Graph(manifest, data)
    data['initial'] = {k:sorted(v) for k, v in graph.cases.items()}
    data['final'] = dict(data['initial'])
    data['qualitaet'] = dict(quellen=True, sprache=True, schutz=True, synthese=True)
    verify(data, manifest)
    return data


class SupplementTest(unittest.TestCase):
    def setUp(self):
        self.c = c = sqlite3.connect(':memory:')
        self.addCleanup(c.close)
        c.row_factory = sqlite3.Row
        c.execute('CREATE TABLE projects(id INTEGER PRIMARY KEY)')
        install(c)
        m = dict(version=5, auftrag='job', basis='basis', fragen={'a':'A', 'b':'B'},
                 baum={'oe':dict(parent='', label='Amt', reportable=True, virtual=False)},
                 quellen={k:dict(person='P', frage=k, berichte={'oe':''}) for k in 'ab'})
        m['fingerprint'] = digest(m)
        self.snapshot = dict(manifest=m, sources={'a':{}, 'b':{}},
                             supplement=dict(refs=['b'], version='base'))
        self.part = subset(self.snapshot)['manifest']
        self.job = dict(id='job', format=5, snapshot=json.dumps(self.snapshot),
                        content_hash='content', scope_hash='scope')
        self.group = dict(content_hash='content', bottom_up_scope_hash='scope')
        base = complete(m, 'a', 'A1')
        c.execute("INSERT INTO ft_jobs VALUES('job',1,'w','o',5,'content','scope',?,'')",
                  (self.job['snapshot'],))
        c.execute("INSERT INTO ft_versions VALUES('base','job',?,?,0,'approved','')",
                  (digest(base), json.dumps(base)))
        c.execute("INSERT INTO ft_active VALUES(1,'w','o','base')")
        c.execute("INSERT INTO ft_bu_edits VALUES('base','statement','A1',NULL,0,1,1)")
        c.execute("INSERT INTO ft_bu_ratings VALUES('base','A1',?,'Neutral')", (digest('Gut'),))

    def submit(self, sid='NEU1', corrupt=False):
        data = complete(self.part, 'b', sid)
        buf = BytesIO()
        with ZipFile(buf, 'w') as out:
            out.writestr('analyse.json', encode(data))
            out.writestr('zahlen.json', encode({} if corrupt else verify(data, self.part)))
        return import_version(self.c, self.job, self.group, buf.getvalue())

    def test_separate_review_keeps_protection_and_ratings(self):
        self.assertEqual(set(self.part['quellen']), {'b'})
        vid, created = self.submit()
        self.assertTrue(created)
        self.assertEqual(self.submit(), (vid, False))
        self.assertEqual(self.c.execute('SELECT version FROM ft_active').fetchone()[0], 'base')
        state, raw = self.c.execute('SELECT state,original FROM ft_versions WHERE id=?',(vid,)).fetchone()
        self.assertEqual(state, 'review')
        self.assertEqual(set(json.loads(raw)['aussagen']), {'A1','NEU1'})
        self.assertEqual(self.c.execute('SELECT protected FROM ft_bu_edits WHERE version=?',(vid,)).fetchone()[0], 1)
        self.assertEqual(self.c.execute('SELECT rating FROM ft_bu_ratings WHERE version=?',(vid,)).fetchone()[0], 'Neutral')

    def test_reject_collisions_invalid_counts_and_partial_questions(self):
        with self.assertRaises(ValueError):
            self.submit('A1')
        with self.assertRaises(ValueError):
            self.submit(corrupt=True)
        self.snapshot['manifest']['quellen']['a']['frage'] = 'b'
        with self.assertRaises(ValueError):
            subset(self.snapshot)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM ft_versions').fetchone()[0], 1)
