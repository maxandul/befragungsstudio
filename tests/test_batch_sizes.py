import json
import unittest
import wave_analysis as wa


class BatchSizeTests(unittest.TestCase):
    def records(self,count=501,length=10):
        return [dict(id=str(i),canonical='q',export_text='x'*length) for i in range(count)]

    def test_answer_boundaries_and_complete_coverage_for_every_profile(self):
        records=self.records()
        for size,maximum,expected in [('small',50,11),('standard',150,4),('large',250,3)]:
            chunks=wa.batches(records,size)
            self.assertEqual(len(chunks),expected)
            self.assertTrue(all(len(items)<=maximum for _,items in chunks))
            self.assertEqual([r['id'] for _,items in chunks for r in items],[r['id'] for r in records])
        for count in (149,150,151):
            self.assertEqual(len(wa.batches(self.records(count),'standard')),1 if count<=150 else 2)

    def test_character_limit_wins_before_answer_limit(self):
        records=self.records(200,5000)
        for size in wa.BATCH_SIZES:
            count_limit,char_limit=wa.batch_limits(size)
            chunks=wa.batches(records,size)
            self.assertGreater(len(chunks),1)
            for i,(_,items) in enumerate(chunks):
                self.assertLess(len(items),count_limit)
                cost=sum(len(json.dumps(dict(id=r['id'],text=r['export_text']),ensure_ascii=False))+2 for r in items)
                self.assertLessEqual(cost,char_limit)
            self.assertEqual(sum(len(items) for _,items in chunks),200)

    def test_question_boundaries_invalid_profile_and_oversized_edits(self):
        records=self.records(2)
        records[1]['canonical']='other'
        self.assertEqual(len(wa.batches(records,'large')),2)
        with self.assertRaises(ValueError):wa.batches(records,'invalid')
        with self.assertRaises(ValueError):wa.batches(self.records(1,65000),'standard')
        self.assertEqual(len(wa.batches(self.records(1,65000),'large')),1)

    def test_ten_thousand_answers_once_per_source(self):
        records=self.records(10000,900)
        for i,r in enumerate(records):
            r['canonical']='q'+str(i%5)
        chunks=wa.batches(records)
        self.assertGreater(len(chunks),200)
        self.assertCountEqual([r['id'] for _,items in chunks for r in items],[r['id'] for r in records])
        self.assertTrue(all(r['canonical']==key for key,items in chunks for r in items))
