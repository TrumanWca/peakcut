"""The official TikTok inbox-upload path: chunking, scope guard and completion."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from studio import accounts


class TikTokDraftTests(unittest.TestCase):
    def test_chunk_sizes_follow_tiktok_transfer_rules(self):
        self.assertEqual(accounts._tt_chunks(4_194_304), (4_194_304, 1))
        self.assertEqual(accounts._tt_chunks(64_000_000), (64_000_000, 1))
        self.assertEqual(accounts._tt_chunks(50_000_123), (10_000_000, 5))
        self.assertEqual(accounts._tt_chunks(120_000_123), (10_000_000, 12))
        with self.assertRaises(ValueError):
            accounts._tt_chunks(0)

    def test_missing_video_upload_scope_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "clip.mp4"
            video.write_bytes(b"video")
            with self.assertRaisesRegex(RuntimeError, "video.upload"):
                accounts.tiktok_draft_upload({"scope": "user.info.basic,video.publish"}, video)

    def test_upload_sends_file_and_waits_for_inbox_delivery(self):
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "clip.mp4"
            video.write_bytes(b"0123456789")
            response = SimpleNamespace(status_code=201, text="")
            with patch.object(accounts, "_tt_post", side_effect=[
                {"upload_url": "https://upload.invalid/token", "publish_id": "draft-123"},
                {"status": "SEND_TO_USER_INBOX"},
            ]) as api, patch.object(accounts.httpx, "put", return_value=response) as put, patch.object(accounts.time, "sleep"):
                result = accounts.tiktok_draft_upload({"scope": "user.info.basic video.upload"}, video)
            self.assertEqual(result, ("draft-123", ""))
            self.assertEqual(api.call_count, 2)
            self.assertEqual(api.call_args_list[0].args[1], "/post/publish/inbox/video/init/")
            self.assertEqual(put.call_count, 1)
            self.assertEqual(put.call_args.kwargs["headers"]["Content-Range"], "bytes 0-9/10")
            self.assertEqual(put.call_args.kwargs["content"], b"0123456789")


if __name__ == "__main__":
    unittest.main(verbosity=2)
