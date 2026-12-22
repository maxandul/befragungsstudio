"""Exercise deletion against disposable databases, including retired formats."""
import re
from unittest import TestCase
from unittest.mock import patch

import test_freetext_review as fixture
from freetext_cleanup import DEPENDENTS


class CleanupTests(TestCase):
    setUp = fixture.ReviewTests.setUp
    add = fixture.ReviewTests.add
    bundle = fixture.ReviewTests.bundle
    persist = fixture.ReviewTests.persist

    def form(self,url):
        page = self.client.get(url)
        self.assertEqual(page.status_code,200)
        return dict(csrf=self.csrf,confirm='yes',
                    revision=re.search('name="revision" value="(.*?)"',page.text)[1])

    def test_active_legacy_and_concurrent_edit(self):
        home='/p/1/freitext-bottom-up?focus_wave=W'
        with patch('freetext_bu_routes.bundles',side_effect=AssertionError('unnecessary rebuild')):
            listing=self.client.get(home)
        self.assertIn('Office · Format 4',listing.text)
        url='/p/1/freitext-loeschen/ft/'+self.job
        initial=self.form(url)
        count=self.db.execute('SELECT count(*) FROM answers').fetchone()[0]
        with self.db as c:
            c.execute("UPDATE ft_versions SET state='approved' WHERE id=?",(self.vid,))
            c.execute("INSERT INTO ft_active VALUES(1,'W',?,?)",(self.office,self.vid))
            c.execute("INSERT INTO ft_jobs VALUES('keep',1,'W','O',5,'a','b','{}','now')")
            c.execute("INSERT INTO ft_versions(id,job,digest,original,state) VALUES('other','keep','a','{}','review')")
            c.execute("INSERT INTO projects(id,name,kind) VALUES(2,'other','other')")
        self.assertEqual(self.client.get(url.replace('/1/','/2/')).status_code,404)
        self.assertEqual(self.client.post(url,data=initial).status_code,400)
        confirmed=self.form(url)
        self.assertEqual(self.client.post(url,data=confirmed).status_code,400)
        self.assertEqual(self.client.post(url,data=dict(confirmed,active='yes')).status_code,303)
        self.assertEqual(self.client.get(url).status_code,404)
        for table in DEPENDENTS:
            self.assertFalse(c.execute(f'SELECT 1 FROM {table} WHERE version=?',(self.vid,)).fetchall())
        self.assertEqual(c.execute('SELECT id FROM ft_versions').fetchone()[0],'other')
        self.assertEqual(c.execute('SELECT count(*) FROM answers').fetchone()[0],count)
        self.assertFalse(c.execute('PRAGMA foreign_key_check').fetchall())

    def test_bottom_up_edits_and_confirmation(self):
        with self.db as c:
            c.execute("INSERT INTO ft_jobs VALUES('new',1,'W','O',5,'a','b','{}','now')")
            for key in ('v1','v2'):
                c.execute("INSERT INTO ft_versions(id,job,digest,original,state) VALUES(?,'new',?,'{}','review')",(key,key))
                c.execute("INSERT INTO ft_bu_edits(version,object_type,object_id) VALUES(?,'statement','a')",(key,))
                c.execute("INSERT INTO ft_changes(version,revision,changes) VALUES(?,1,'{}')",(key,))
        url='/p/1/freitext-loeschen/ft/new'
        data=self.form(url)
        self.assertEqual(self.client.post(url,data=dict(data,csrf='')).status_code,400)
        self.assertEqual(self.client.post(url,data=dict(data,confirm='')).status_code,400)
        self.assertEqual(self.client.post(url,data=data).status_code,303)
        for table in ('ft_versions','ft_bu_edits','ft_changes'):
            field='id' if table=='ft_versions' else 'version'
            self.assertFalse(c.execute(f"SELECT 1 FROM {table} WHERE {field} IN ('v1','v2')").fetchall())
        self.assertTrue(c.execute('SELECT 1 FROM ft_versions WHERE id=?',(self.vid,)).fetchone())

    def test_archived_wave_and_single_jobs(self):
        with self.db as c:
            for table in ('wave_text_jobs','text_jobs'):
                c.execute(f'CREATE TABLE {table}(id TEXT PRIMARY KEY,project,wave)')
                c.execute(f"INSERT INTO {table} VALUES('old',1,'Archiv')")
            children=('wave_text_parts','text_concerns','wave_syntheses')
            for table in children:
                c.execute(f'CREATE TABLE {table}(job,revision)')
                c.executemany(f'INSERT INTO {table} VALUES(?,1)',[('old',),('other',)])
        home=self.client.get('/p/1/freitext-bottom-up?focus_wave=Archiv')
        self.assertIn('Wellenauftrag',home.text)
        for kind in ('wave','single'):
            url='/p/1/freitext-loeschen/'+kind+'/old'
            self.assertEqual(self.client.post(url,data=self.form(url)).status_code,303)
        for table in children:
            self.assertEqual([r[0] for r in c.execute(f'SELECT job FROM {table}')],['other'])
        url='/p/1/freitext-komprimieren'
        self.assertEqual(self.client.post(url,data={'csrf':self.csrf}).status_code,400)
        self.assertEqual(self.client.post(url,data={'csrf':self.csrf,'confirm':'yes'}).status_code,303)
        self.assertEqual(self.db.execute('PRAGMA quick_check').fetchone()[0],'ok')
