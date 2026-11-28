import hashlib
from io import BytesIO
import tarfile
import unittest

from scripts.acquire import checked_members


def archive(name, payload):
    raw = BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as stream:
        member = tarfile.TarInfo("authored-root/" + name)
        member.size = len(payload)
        stream.addfile(member, BytesIO(payload))
    return raw.getvalue()


class AcquisitionTests(unittest.TestCase):
    def test_exact_sha_size_and_git_blob_identity_are_all_required(self):
        payload = b"authored source bytes"
        record = {
            "path": "fixture.txt",
            "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "blob_sha": hashlib.sha1(
                b"blob " + str(len(payload)).encode() + b"\0" + payload
            ).hexdigest(),
        }
        self.assertEqual(
            checked_members(archive("fixture.txt", payload), [record]),
            {"fixture.txt": payload},
        )
        for field in ("sha256", "blob_sha", "bytes"):
            corrupt = dict(record)
            corrupt[field] = 1 if field == "bytes" else "0" * len(record[field])
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "identity failed"),
            ):
                checked_members(archive("fixture.txt", payload), [corrupt])

    def test_unexpected_or_traversal_path_is_rejected_before_writing(self):
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            checked_members(archive("../outside.txt", b"authored"), [])


if __name__ == "__main__":
    unittest.main()
