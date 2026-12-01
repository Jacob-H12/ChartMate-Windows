import unittest
from unittest.mock import patch
from temporal import scan_times, clock_values, units
import time_assignment as ta

class ClockTests(unittest.TestCase):
    def test_reported_transcript_clock_coverage(self):
        from pathlib import Path
        text=Path(__file__).with_name('regression_transcript.txt').read_text()
        clocks=[c for c in scan_times(text) if c['kind']!='duration']
        self.assertEqual([c['value'] for c in clocks],['08:30','11:00','09:00','10:00','13:00','08:00','10:30','08:15','10:15','11:00','15:00','15:00','14:15','14:00',''])
        self.assertEqual(clocks[-1]['status'],'ambiguous')
        self.assertEqual(''.join(p['text'] for p in units(text)),text)
    def test_at_duration_not_clock(self):
        c=scan_times('Measured at 10 minutes after administration.')
        self.assertEqual(len(c),1);self.assertEqual(c[0]['kind'],'duration')

    def test_equivalent_numeric_formats(self):
        for h in range(1,13):
            for minute in (0,5,15,30,45,59):
                for ampm in ('AM','PM'):
                    expected=f'{h%12+(12 if ampm=="PM" else 0):02d}:{minute:02d}'
                    for expression in (f'{h}:{minute:02d} {ampm}',f'{h}.{minute:02d} {ampm}',f'{h} {minute:02d} {ampm}',f'{h}{minute:02d} {ampm}'):
                        with self.subTest(expression=expression):self.assertEqual(clock_values(expression),{expected})
    def test_words_and_relative(self):
        cases={'eight thirty in the morning':'08:30','ten fifteen AM':'10:15','eight twenty-five this morning':'08:25','half past eight a.m.':'08:30','quarter past one PM':'13:15','quarter to twelve AM':'23:45','quarter to twelve PM':'11:45','noon':'12:00','midnight':'00:00','eight o\'clock AM':'08:00'}
        for raw,expected in cases.items():
            with self.subTest(raw=raw):self.assertEqual(clock_values(raw),{expected})
    def test_ambiguous_not_partial_match(self):
        for raw in ['10 or 5 a.m.','at eight thirty','half past eight','at 10 30','twelve at night']:
            with self.subTest(raw=raw):
                c=scan_times(raw);self.assertEqual(len(c),1);self.assertEqual(c[0]['value'],'')
    def test_invalid_not_partial_match(self):
        for raw in ['2.63 AM','25:10','13 AM','8300 PM']:
            self.assertFalse(clock_values(raw))
    def test_no_clocks_from_measurements(self):
        self.assertEqual(scan_times('Pulse 82; BP 116/72; temperature 36.7; three contractions per 10 minutes.' )[-1]['kind'],'duration')
        self.assertFalse(clock_values('Pulse 82; BP 116/72; temperature 36.7; three contractions per 10 minutes.'))
    def test_approximation_and_whitespace(self):
        self.assertEqual(scan_times('Around 8 30 AM')[0]['status'],'uncertain')
        self.assertEqual(clock_values('8\n30 a. m.'),{'08:30'})
    def test_digit_lowercase_and_newline_boundaries(self):
        text='Temperature 36.7. 11 a.m. pulse 81. labor observations at 9 a.m.\nthree contractions.'
        p=units(text);self.assertEqual(''.join(x['text'] for x in p),text)
        self.assertTrue(any(x['text'].startswith('11 a.m.') for x in p))
        self.assertTrue(any(x['text'].startswith('labor observations') for x in p))
    def test_same_sentence_recording_vs_observation_units(self):
        text='Recorded at 2 15 PM, this observation was at 2 PM and pulse was 91.'
        p=units(text);self.assertGreaterEqual(len(p),2);self.assertEqual(''.join(x['text'] for x in p),text)

class ContinuousTests(unittest.TestCase):
    def split(self,text):return ta.split_transcript(text)['segments']
    def test_header_and_measurements_stay_together(self):
        t='For the assessment at 8 30 a.m. I recorded a maternal pulse of 82. Her blood pressure is 116/72. 11 a.m. pulse 81.'
        s=self.split(t);self.assertEqual(len(s),2);self.assertEqual(s[0]['time'],'08:30');self.assertIn('116/72',s[0]['text']);self.assertTrue(s[1]['text'].startswith('11 a.m.'))
    def test_newlines_do_not_create_observations(self):
        t='Assessment at 8 AM.\nPulse 82.\nTemperature 37.1.\nCompanion present.'
        self.assertEqual(len(self.split(t)),1)
    def test_no_llm_assignment_failure(self):
        with patch.object(ta.llm,'extract_local',side_effect=AssertionError('Must not call LLM for segmentation')):
            r=ta.split_transcript('At 8 AM pulse 80. More text.')
        self.assertTrue(r['assignment_validated']);self.assertFalse(any(s.get('requires_review') for s in r['segments']))
    def test_no_clock_one_unknown_block(self):
        s=self.split('Pulse 82. BP 116/72. Temperature 36.7.');self.assertEqual(len(s),1);self.assertEqual(s[0]['time'],'')
    def test_repeated_clock_and_return(self):
        s=self.split('At 3 PM companion present. Pulse at 3 PM is 83. At 4 PM pulse 84. At 3 PM BP 110/70.')
        self.assertEqual([x['time'] for x in s],['15:00','16:00','15:00'])
    def test_recording_and_duration_do_not_split(self):
        s=self.split('At 2 PM pulse 91. Two contractions per 10 minutes. I am recording this at 2 15 PM. More text.')
        self.assertEqual(len(s),1);self.assertEqual(s[0]['time'],'14:00')
    def test_supportive_care(self):
        s=self.split('Supportive care at 10 AM. She sits upright. Pain relief not yet given. At 11 AM pulse 80.')
        self.assertEqual(len(s),2);self.assertIn('not yet given',s[0]['text'])
    def test_invalid_clock_starts_unknown_block(self):
        s=self.split('At 8 AM pulse 80. At 2.63 AM pulse 100. No temperature reading.')
        self.assertEqual(len(s),2);self.assertEqual(s[1]['time'],'');self.assertIn('No temperature',s[1]['text'])
    def test_sentence_final_time_owns_its_subject(self):
        s=self.split('At 10 AM pulse 80. Her companion was absent at 11 AM. At 3 PM her companion is present.')
        self.assertEqual([x['time'] for x in s],['10:00','11:00','15:00']);self.assertTrue(s[1]['text'].startswith('Her companion'))
    def test_recorded_case_continuous_coverage(self):
        from pathlib import Path
        t=Path(__file__).with_name('regression_transcript.txt').read_text();s=self.split(t)
        self.assertEqual(len(s),13);self.assertEqual(''.join(x['text'] for x in s),t)
        self.assertIn('36.7 degrees',s[0]['text']);self.assertEqual(s[0]['time'],'08:30')
        self.assertIn('112/69',next(x for x in s if x['time']=='08:15')['text'])
        self.assertEqual(s[-1]['time'],'');self.assertIn('second stage',s[-1]['text'])

if __name__=='__main__':unittest.main()
