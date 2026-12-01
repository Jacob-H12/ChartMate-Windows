import unittest
from unittest.mock import patch
import segmentation as s

class SegmentTests(unittest.TestCase):
    def item(self,n,t=None,status='unknown',source=''):
        return dict(start_unit=n,time=t,time_source=source,status=status,reason='Review')
    def test_lossless_and_prefix(self):
        text=' She is upright. At 8 a.m. pulse is 76. At 2.15 P.M. pulse is 80.\n'
        p=s.units(text)
        self.assertEqual(''.join(x['text'] for x in p),text)
        self.assertEqual(len(p),3)
        out=s.validate_segments({'segments':[self.item(0),self.item(1,'08:00','explicit','8 a.m.'),self.item(2,'14:15','explicit','2.15 P.M.')]},text,p)
        self.assertEqual(''.join(x['text'] for x in out),text)
        self.assertEqual([x['time'] for x in out],['','08:00','14:15'])
    def test_clock_forms(self):
        for phrase,expected in [('one p.m.','13:00'),('815 A.M.','08:15'),('12 AM','00:00'),('12 p.m.','12:00'),('23:15','23:15')]:
            self.assertIn(expected,s.clock_values(phrase))
        self.assertFalse(s.clock_values('2.63 A.M.'))
        self.assertFalse(s.clock_values('two contractions in 10 minutes'))
    def test_missing_prefix_rejected(self):
        text='Context. At 8 AM pulse 70.'
        with self.assertRaises(ValueError):s.validate_segments({'segments':[self.item(1)]},text,s.units(text))
    def test_duplicate_boundary_rejected(self):
        with self.assertRaises(ValueError):s.validate_segments({'segments':[self.item(0),self.item(0)]},'Hello',s.units('Hello'))
    def test_wrong_time_and_outside_source_withheld(self):
        text='At 8 AM pulse 70. At 9 AM pulse 80.'
        out=s.validate_segments({'segments':[self.item(0,'09:00','explicit','9 AM'),self.item(1,'10:00','explicit','9 AM')]},text,s.units(text))
        self.assertEqual([x['time'] for x in out],['',''])
    def test_uncertainty_kept(self):
        text='Maybe at one p.m. pulse 76.'
        out=s.validate_segments({'segments':[self.item(0,'13:00','uncertain','one p.m.')]},text,s.units(text))
        self.assertEqual(out[0]['status'],'uncertain');self.assertFalse(out[0]['confirmed'])
    def test_single_isolation_and_no_invented_date(self):
        model={'observations':[{'observation_date':'2023-10-05','observation_time':'15:00','time_sources':['anything'],'warnings':[],'fields':{},'unmatched':[]}],'test_metadata':{}}
        with patch.object(s.llm,'extract_local',return_value=model) as mocked:
            out=s.extract_segment({'text':'Pulse 76.','time':'08:00','date':'','confirmed':True})
            self.assertEqual(mocked.call_args.args,('Pulse 76.',))
            self.assertEqual(out['observations'][0]['observation_time'],'08:00')
            self.assertEqual(out['observations'][0]['observation_date'],'')
    def test_requires_confirmation(self):
        with patch.object(s.llm,'extract_local') as mocked:
            with self.assertRaises(ValueError):s.extract_segment({'text':'Pulse 76.'})
            mocked.assert_not_called()
    def test_multiple_results_rejected(self):
        with patch.object(s.llm,'extract_local',return_value={'observations':[{},{}]}):
            with self.assertRaises(ValueError):s.extract_segment({'text':'Pulse 76.','confirmed':True})
    def test_invalid_date_and_time_rejected(self):
        for field,value in [('time','02:63'),('date','2026-02-30')]:
            with self.assertRaises(ValueError):s.extract_segment({'text':'Pulse 76.','confirmed':True,field:value})

class AutomaticTests(unittest.TestCase):
    def run_auto(self, status, time, source):
        model={'observations':[{'warnings':[], 'fields':{}, 'unmatched':[]}], 'test_metadata':{}}
        with patch.object(s.llm,'extract_local',return_value=model):
            return s.extract_segment({'text':'Maybe at 8 AM pulse 76.','mode':'automatic','confirmed':False,'time':time,'date':'2023-10-05','time_source':source,'time_status':status})
    def test_automatic_does_not_claim_review(self):
        r=self.run_auto('explicit','08:00','8 AM')
        self.assertFalse(r['segment']['confirmed'])
        self.assertEqual(r['observations'][0]['observation_time'],'08:00')
        self.assertEqual(r['observations'][0]['observation_date'],'')
    def test_uncertain_time_blank(self):
        self.assertEqual(self.run_auto('uncertain','08:00','8 AM')['observations'][0]['observation_time'],'')
    def test_ungrounded_time_blank(self):
        self.assertEqual(self.run_auto('explicit','09:00','8 AM')['observations'][0]['observation_time'],'')

if __name__=='__main__':unittest.main()
