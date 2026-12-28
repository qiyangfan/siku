from pathlib import Path

from scripts.build_sidecar import _hash_file
from scripts.generate_cask import sha256
from scripts.pandoc_resources import _sha256_file

from siku.hashing import sha256_of


def test_build_scripts_use_the_shared_file_hash(tmp_path: Path) -> None:
    target = tmp_path / "artifact.bin"
    target.write_bytes(b"siku build artifact\x00with bytes")

    expected = sha256_of(target)
    assert _hash_file(target) == expected
    assert _sha256_file(target) == expected
    assert sha256(target) == expected
