import io,json,unittest
from unittest.mock import patch
import local_llm as llm
from test_local_llm import response,TEXT
class UpgradeTests(unittest.TestCase):
 def test_more_than_twelve_observations_survive(self):
  d=response();d['observations']=[response()['observations'][0] for _ in range(20)]
  self.assertEqual(len(llm.validate(d,TEXT)['observations']),20)
 def test_quantized_model_request_and_metadata(self):
  with patch.object(llm,'MODEL','qwen3:8b-q4_K_M'),patch.object(llm,'build_opener') as m:
   m.return_value.open.return_value=io.BytesIO(json.dumps({'message':{'content':json.dumps(response())},'done_reason':'stop'}).encode())
   r=llm.extract_local(TEXT)
   payload=json.loads(m.return_value.open.call_args.args[0].data)
   self.assertEqual(payload['model'],'qwen3:8b-q4_K_M')
   self.assertEqual(payload['options']['num_ctx'],16384)
   self.assertEqual(payload['options']['num_predict'],8192)
   self.assertGreaterEqual(r['test_metadata']['processing_seconds'],0)
 def test_unsupported_model_never_contacts_service(self):
  with patch.object(llm,'MODEL','other-cloud'),patch.object(llm,'build_opener') as m:
   with self.assertRaises(ValueError):llm.extract_local(TEXT)
   m.assert_not_called()
if __name__=='__main__':unittest.main()
