"""Acquire the pinned MIT native artifact and verify every declared blob."""

import hashlib
from io import BytesIO
from pathlib import Path
import tarfile
import tempfile
import urllib.request

from src.records import loads
from src.native import NATIVE, REVISION, ROOT


def checked_members(archive, manifest):
    expected = {record["path"]: record for record in manifest}
    found = {}
    with tarfile.open(fileobj=BytesIO(archive), mode="r:gz") as stream:
        for member in stream.getmembers():
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("Unexpected non-file member in native archive")
            parts = member.name.split("/", 1)
            if len(parts) != 2 or parts[1] not in expected or parts[1] in found:
                raise ValueError("Unexpected or repeated native artifact path")
            name = parts[1]
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("Unsafe native artifact path")
            payload = stream.extractfile(member).read()
            record = expected[name]
            git_blob = b"blob " + str(len(payload)).encode() + b"\0" + payload
            if (
                len(payload) != record["bytes"]
                or hashlib.sha256(payload).hexdigest() != record["sha256"]
                or hashlib.sha1(git_blob).hexdigest() != record["blob_sha"]
            ):
                raise ValueError(f"Native byte identity failed: {name}")
            found[name] = payload
    if set(found) != set(expected):
        raise ValueError("Native archive is incomplete")
    return found


def main():
    manifest = loads((ROOT / "results/native-manifest.json").read_text())
    if NATIVE.exists():
        for record in manifest:
            if (
                hashlib.sha256((NATIVE / record["path"]).read_bytes()).hexdigest()
                != record["sha256"]
            ):
                raise ValueError(
                    "Existing native tree differs; it will not be overwritten"
                )
        print("Existing pinned native tree matches all declared source hashes")
        return
    url = f"https://codeload.github.com/sierra-research/tau-bench/legacy.tar.gz/{REVISION}"
    with urllib.request.urlopen(url, timeout=120) as response:
        payload = response.read()
    members = checked_members(payload, manifest)
    NATIVE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=NATIVE.parent) as directory:
        staged = Path(directory) / "native"
        staged.mkdir()
        for name, content in members.items():
            path = staged / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        staged.rename(NATIVE)
    print(f"Acquired and verified {len(members)} pinned native files")


if __name__ == "__main__":
    main()
