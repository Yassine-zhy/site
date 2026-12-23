"""Les fichiers gardés par le navigateur (serve.py, étape 67)."""

import serve


def test_versioned_file_is_kept_a_year():
    assert b"immutable" in serve.keep("/app/static/fv3d/engine.js", b"v=abc123")


def test_code_without_version_is_always_checked():
    assert serve.keep("/app/static/fv3d/photos.js", b"") == b"no-cache"
    assert serve.keep("/app/static/fv3d/photos.js", b"v=") == b"no-cache"


def test_images_without_version_are_kept_a_day_and_pages_never():
    assert serve.keep("/app/static/renders/bell.webp", b"") == b"public, max-age=86400"
    assert serve.keep("/markets", b"v=1") is None
