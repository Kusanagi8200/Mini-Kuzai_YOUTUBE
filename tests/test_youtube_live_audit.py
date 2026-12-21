import importlib.util
import unittest
from pathlib import Path
from unittest.mock import Mock

spec = importlib.util.spec_from_file_location("youtube_live_audit",
    Path(__file__).resolve().parents[1] / "tools" / "youtube_live_audit.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class YouTubeLiveAuditTests(unittest.TestCase):
    def setUp(self):
        self.video_id = "AbCdEf12345"
        self.item = {"id":self.video_id, "snippet":{"channelId":module.TARGET_CHANNEL},
                     "status":{"privacyStatus":"public","uploadStatus":"processed"}}

    def test_exact_live_public(self):
        session = Mock()
        session.get.return_value.status_code = 200
        session.get.return_value.json.return_value = {"items":[self.item]}
        self.assertTrue(module.observe(session,self.video_id))
        session.get.assert_called_once_with(module.URL,
            params={"part":"snippet,status","id":self.video_id},timeout=15,allow_redirects=False)
        session.post.assert_not_called()

    def test_private_wrong_channel_and_unprocessed_denied(self):
        for key,value in (("privacyStatus","private"),("privacyStatus","unlisted"),
                          ("uploadStatus","uploaded")):
            item = dict(self.item,status=dict(self.item["status"],**{key:value}))
            self.assertFalse(module.verified({"items":[item]},self.video_id))
        self.assertFalse(module.verified({"items":[dict(self.item,snippet={"channelId":"other"})]},self.video_id))
        self.assertFalse(module.verified({"items":[dict(self.item,id="other")]},self.video_id))

    def test_missing_duplicate_unavailable(self):
        for items in ([],[self.item,self.item],None):
            self.assertFalse(module.verified({"items":items},self.video_id))
        session = Mock()
        session.get.return_value.status_code = 403
        self.assertFalse(module.observe(session,self.video_id))
        session.get.return_value.json.assert_not_called()
        session.get.reset_mock()
        self.assertFalse(module.observe(session,"invalid"))
        session.get.assert_not_called()
