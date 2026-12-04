"""OpenAI reads the document when Gemini cannot (services mocked; nothing is sent anywhere)."""
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings

from Applicants.document_check import DocumentAIUnavailable, ask_ai, ask_openai, check_document
from Applicants.test_document_check import AI_ON, pdf, reading

BACKUP = dict(AI_ON, OPENAI_API_KEY="test-openai-key", OPENAI_MODEL="test-vision-model")
JPEG = b"\xff\xd8\xff" + b"x" * 20


def fake_openai(reply):
    """A stand-in OpenAI client whose chat.completions.create returns `reply` as the message text."""
    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])
    return client


@override_settings(**BACKUP)
class OpenAIBackupTests(TestCase):
    @patch('Applicants.document_check.ask_gemini', side_effect=DocumentAIUnavailable('error'))
    def test_backup_answers_when_gemini_fails(self, gemini):
        client = fake_openai(json.dumps(reading()))
        with patch('openai.OpenAI', return_value=client) as make:
            result, model = ask_ai(JPEG, 'image/jpeg')
        self.assertEqual(model, 'openai:test-vision-model')
        self.assertTrue(result['is_valid_document'])
        self.assertEqual(make.call_args.kwargs['max_retries'], 0)
        sent = client.chat.completions.create.call_args.kwargs
        self.assertEqual(sent['model'], 'test-vision-model')
        self.assertEqual(sent['response_format'], {'type': 'json_object'})
        part = sent['messages'][0]['content'][0]
        self.assertEqual(part['type'], 'image_url')
        self.assertTrue(part['image_url']['url'].startswith('data:image/jpeg;base64,'))

    def test_pdf_is_sent_as_a_file(self):
        client = fake_openai(json.dumps(reading()))
        with patch('openai.OpenAI', return_value=client):
            ask_openai(b'%PDF-1.7 test', 'application/pdf')
        part = client.chat.completions.create.call_args.kwargs['messages'][0]['content'][0]
        self.assertEqual(part['type'], 'file')
        self.assertTrue(part['file']['file_data'].startswith('data:application/pdf;base64,'))

    @patch('Applicants.document_check.ask_gemini', return_value=reading())
    def test_gemini_stays_first_when_it_works(self, gemini):
        with patch('openai.OpenAI') as make:
            _, model = ask_ai(JPEG, 'image/jpeg')
        make.assert_not_called()
        self.assertNotIn('openai', model)

    @patch('Applicants.document_check._take_ai_slot', return_value=False)
    @patch('Applicants.document_check.ask_gemini')
    def test_per_minute_limit_is_not_bypassed(self, gemini, slot):
        with patch('openai.OpenAI') as make, self.assertRaises(DocumentAIUnavailable):
            ask_ai(JPEG, 'image/jpeg')
        gemini.assert_not_called()
        make.assert_not_called()

    @patch('Applicants.document_check.ask_gemini', side_effect=DocumentAIUnavailable('error'))
    def test_both_failing_lets_the_applicant_continue(self, gemini):
        with patch('openai.OpenAI', return_value=fake_openai('not json')):
            check = check_document(pdf(b'both-down'), None, 'NEW')
        self.assertEqual(check.status, 'unavailable')

    @override_settings(OPENAI_MODEL='')
    @patch('Applicants.document_check.ask_gemini', side_effect=DocumentAIUnavailable('error'))
    def test_backup_is_off_until_a_model_is_set(self, gemini):
        with patch('openai.OpenAI') as make, self.assertRaises(DocumentAIUnavailable):
            ask_ai(JPEG, 'image/jpeg')
        make.assert_not_called()

    @override_settings(DOCUMENT_AI_PROVIDER='openai')
    @patch('Applicants.document_check.ask_gemini', return_value=reading())
    def test_openai_can_be_first(self, gemini):
        with patch('openai.OpenAI', return_value=fake_openai(json.dumps(reading()))):
            _, model = ask_ai(JPEG, 'image/jpeg')
        self.assertEqual(model, 'openai:test-vision-model')
        gemini.assert_not_called()
