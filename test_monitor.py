import unittest
from monitor import classify, duplicate, norm, canonical, parse_date
class RulesTest(unittest.TestCase):
 def test_classify(self):
  self.assertEqual(classify("Mayan OTT release date announced")[0],"OTT release")
  self.assertEqual(classify("Mayan OTT release date announced")[1],"Announcement / planned")
  self.assertEqual(classify("Mayan now streaming")[1],"Reported available")
  self.assertEqual(classify("Movie Official Trailer",True)[0],"Trailer")
  self.assertEqual(classify("Anime episode 5 release date")[0],"Episode release")
  self.assertIsNone(classify("Actor wedding photos"))
  self.assertIsNone(classify("Movie trailer reaction"))
  self.assertIsNone(classify("Movie review and OTT release"))
 def test_duplicates(self):
  old=[{"title":norm("Mayan official trailer released"),"kind":"Trailer","status":"Official upload"}]
  self.assertTrue(duplicate({"title":"Mayan trailer"}, "Trailer","Official upload",old))
  self.assertFalse(duplicate({"title":"Mayan teaser"}, "Teaser","Official upload",old))
 def test_url(self):
  self.assertEqual(canonical("https://a.com/x?utm_source=r&v=4#s"),"https://a.com/x?v=4")
 def test_date(self):
  self.assertIsNotNone(parse_date("2026-12-30T10:30:00Z"))
if __name__=="__main__":unittest.main()
