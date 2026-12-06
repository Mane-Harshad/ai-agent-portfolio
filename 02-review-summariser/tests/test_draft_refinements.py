import unittest
from backend.analyser import validate_draft
class DraftRefinements(unittest.TestCase):
    def test_indirect_commitments(self):
        for text in ['Your comments will be shared with the relevant teams.','We appreciate your feedback and will look into this.','Your comments will be addressed appropriately.','Thank you for your patience as we look into this matter.','We take such comments seriously and will address them internally.','Your complaint has been forwarded.','We are investigating this issue.']:
            with self.subTest(text=text),self.assertRaises(ValueError):validate_draft(text)
    def test_neutral_acknowledgement(self):
        for text in ['Thank you for your feedback. We appreciate your comments about the room.','We are pleased that you enjoyed the view and apologise for the noise.','Your comments are valuable in understanding your experience.']:
            with self.subTest(text=text):self.assertEqual(validate_draft(text),text)
