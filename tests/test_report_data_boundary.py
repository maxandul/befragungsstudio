import unittest

from organisation import tree
from report_data_boundary import freetext_unit, quantitative_row


class ReportBoundaryTests(unittest.TestCase):
    def test_scale_frequencies_and_private_fields_are_not_serialized(self):
        row=dict(type='scale',n=5,mean=4,counts={'4':5},texts=['SECRET'],
                 texts_by_source={'private':'SECRET'},private='SECRET')
        self.assertEqual(quantitative_row(row),dict(type='scale',n=5,mean=4))
        row['type']='choice_multiple'
        self.assertEqual(quantitative_row(row),dict(type='choice_multiple',n=5,mean=4,counts={'4':5}))
        row['type']='text'
        with self.assertRaises(ValueError):
            quantitative_row(row)

    def test_ambiguous_legacy_and_multi_office_never_resolve(self):
        dims={('W','1'):dict(Amt='A',Team='Gleich'),('W','2'):dict(Amt='B',Team='Gleich')}
        nodes=tree([],dims.values())
        self.assertIsNone(freetext_unit(None,'Team','Gleich','W',dims,nodes))
        self.assertIsNone(freetext_unit(None,'','','W',dims,nodes))
        specific=next(n for n in nodes if n['path']==[('Amt','A'),('Team','Gleich')])
        self.assertEqual(freetext_unit(specific,'','','W',dims,nodes),specific['id'])
        self.assertIsNone(freetext_unit(specific,'','','OLD',dims,nodes))

    def test_implicit_unit_and_total_for_dimensionless_survey(self):
        dims={('W','1'):dict(Amt='A',Team='T'),('OLD','2'):dict(Amt='B')}
        nodes=tree([],dims.values())
        root=next(n for n in nodes if n['path']==[('Amt','A')])
        self.assertEqual(freetext_unit(None,'','','W',dims,nodes),root['id'])
        dims[('W','2')]={}
        self.assertIsNone(freetext_unit(None,'','','W',dims,nodes))
        self.assertEqual(freetext_unit(None,'','','W',{('W','2'):{}},nodes),'total')
