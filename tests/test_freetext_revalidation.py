"""Safe reuse of the already imported analysis after non-textual changes."""
import json
import re
from unittest import TestCase

from freetext_revalidation import equivalent
import test_freetext_output as fixture


class RevalidationTests(TestCase):
    setUp = fixture.OutputTests.setUp
    add = fixture.OutputTests.add
    bundle = fixture.OutputTests.bundle
    propose = fixture.OutputTests.propose
    commit = fixture.OutputTests.commit
    state = fixture.OutputTests.state
    persist = fixture.OutputTests.persist
    statement = fixture.OutputTests.statement
    output = fixture.OutputTests.output
    unit = fixture.OutputTests.unit

    def add_nontext_participant(self):
        with self.db as c:
            c.execute("""INSERT INTO answers SELECT project,wave,'new-person',source,'',date,raw
                       FROM answers WHERE feedback='A-T-1-'""")
        group=self.bundle()
        self.assertNotEqual(group['scope_hash'],self.group['scope_hash'])
        self.assertEqual(group['content_hash'],self.group['content_hash'])
        return group

    def job_row(self):
        return self.db.execute('SELECT * FROM ft_jobs WHERE id=?',(self.job,)).fetchone()

    def submit(self,revision):
        return self.client.post('/p/1/freitext/'+self.job,data=dict(
            csrf=self.csrf,revision=revision,action='revalidate'))

    def form_revision(self):
        page=self.client.get('/p/1/freitext/'+self.job)
        self.assertIn('Auswertung erneut prüfen',page.text)
        return re.search('name="revision" value="(.*?)"',page.text)[1]

    def test_reopen_preserves_approved_analysis_but_requires_explicit_release(self):
        self.commit('topic','u',label='HR-Korrektur')
        self.commit('release','')
        before=self.output()
        prior=self.job_row()
        group=self.add_nontext_participant()
        self.assertTrue(equivalent(prior,group,json.loads(prior['snapshot'])))
        self.assertIsNone(self.output())
        self.assertIn('Bestehende Auswertung erneut prüfen',self.client.get('/p/1/freitext').text)
        revision=self.form_revision()
        self.assertEqual(self.submit('wrong').status_code,400)
        response=self.submit(revision)
        self.assertEqual(response.status_code,303)
        self.assertEqual(response.location,self.base)
        self.assertIsNone(self.output())
        self.assertEqual(self.client.get(self.base).status_code,200)
        self.assertIn('Freigabe prüfen',self.client.get(self.base).text)
        current=self.job_row()
        self.assertEqual(current['scope_hash'],group['scope_hash'])
        old,new=json.loads(prior['snapshot']),json.loads(current['snapshot'])
        self.assertEqual(old['manifest'],new['manifest'])
        self.assertEqual(old['sources'],new['sources'])
        self.assertEqual(new['revalidations'][-1]['previous_scope'],prior['scope_hash'])
        self.assertEqual(self.state().topics['u']['label'],'HR-Korrektur')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM ft_versions').fetchone()[0],1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM ft_active').fetchone()[0],0)
        self.assertEqual(self.submit(revision).status_code,400)
        self.commit('release','')
        self.assertEqual(self.output(),before)

    def test_changed_input_refuses_revalidation_even_with_old_form(self):
        self.commit('release','')
        self.add_nontext_participant()
        revision=self.form_revision()
        with self.db as c:
            c.execute("UPDATE answers SET answer='Neue Antwort' WHERE feedback='A-T-1-'")
        self.assertNotIn('name="action" value="revalidate"',self.client.get('/p/1/freitext/'+self.job).text)
        self.assertEqual(self.submit(revision).status_code,400)
        self.assertIsNone(self.output())

    def test_changed_scope_or_manifest_refuses_revalidation(self):
        group=self.add_nontext_participant()
        row=self.job_row()
        snap=json.loads(row['snapshot'])
        # Test that equal content hashes alone never grant permission.
        self.assertTrue(equivalent(row,group,snap))
        ref=next(iter(snap['sources']))
        key=tuple(snap['sources'][ref]['key'])
        for r in group['sources']:
            if tuple(r['key'])==key:
                r['allowed']={};break
        self.assertFalse(equivalent(row,group,snap))
        group=self.bundle()
        snap['manifest']['quellen'][ref]['berichte']=[]
        self.assertFalse(equivalent(row,group,snap))

    def test_review_draft_preserved_without_auto_activation(self):
        group=self.add_nontext_participant()
        before=self.db.execute('SELECT original,revision FROM ft_versions WHERE id=?',(self.vid,)).fetchone()
        self.assertEqual(self.submit(self.form_revision()).status_code,303)
        after=self.db.execute('SELECT original,revision,state FROM ft_versions WHERE id=?',(self.vid,)).fetchone()
        self.assertEqual(after['original'],before['original'])
        self.assertEqual(after['revision'],before['revision']+1)
        self.assertEqual(after['state'],'review')
        self.assertIsNone(self.output())
