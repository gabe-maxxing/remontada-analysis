"""Crowzip stays optional. Only explicitly supplied status prose may shrink."""
from unittest import TestCase
from unittest.mock import patch
from types import ModuleType
from remontada.crow import _encoder, crow_message


class CrowMessageTests(TestCase):
    def setUp(self):
        _encoder.cache_clear()
        self.addCleanup(_encoder.cache_clear)

    def test_missing_encoder_and_bad_codebook(self):
        sample = 'The video is ready for review.'
        with patch.dict('sys.modules',{'crowzip':None}):
            self.assertEqual(crow_message(sample),sample)
        stub = ModuleType('crowzip')
        stub.encode = lambda text: self.fail('Do not build the default codebook')
        with patch.dict('sys.modules',{'crowzip':stub}),patch('remontada.crow.files') as files:
            files.return_value.joinpath.return_value.read_bytes.return_value = b'{}'
            self.assertEqual(crow_message(sample),sample)

    def test_explicit_codebook_and_abbreviations(self):
        stub = ModuleType('crowzip')
        calls = []
        def encode(text,*,book):
            calls.append((text,book))
            return 'T7 done. All ✓.'
        stub.encode = encode
        raw = b'{"entries":[]}'
        from hashlib import sha256
        with patch.dict('sys.modules',{'crowzip':stub}),patch('remontada.crow.files') as files,patch('remontada.crow.BOOK_SHA256',sha256(raw).hexdigest()):
            files.return_value.joinpath.return_value.read_bytes.return_value = raw
            sample = 'Task 7 is done. All tests passed.'
            self.assertEqual(crow_message(sample),'T7 done. All ✓.')
            self.assertEqual(calls,[(sample,dict(entries=[]))])

    def test_unchanged_unless_useful_and_shorter(self):
        for text,answer in [('OK','✓'),('Yes','✓'),('The',''),('Task 7 is done.','T8 done.'),
                            ('The benchmark is not done.','benchmark done.'),
                            ('The pass rate is 95%.','pass rate 95.')]:
            with patch('remontada.crow._encoder',return_value=lambda s:answer):
                self.assertEqual(crow_message(text),text)

    def test_structured_data_and_qualifiers(self):
        with patch('remontada.crow._encoder') as encoder:
            for text in ('','{"ready":"the video is ready"}','[1,2]','true','track_1',
                         'remontada select tracks.json','git add the video','The test\nis done',
                         'The export should be ready.','The tests will pass.','https://example.com/the/data'):
                self.assertEqual(crow_message(text),text)
            encoder.assert_not_called()
        with self.assertRaises(TypeError):
            crow_message({'task':'7'})
