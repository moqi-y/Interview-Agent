from io import BytesIO

import pytest
from fastapi import HTTPException, UploadFile

from api.routes.upload import _safe_save


def test_upload_rejects_unsupported_extension(tmp_path):
    upload = UploadFile(filename="../../secret.exe", file=BytesIO(b"bad"))
    with pytest.raises(HTTPException) as error:
        _safe_save(upload, str(tmp_path), 1024)
    assert error.value.status_code == 400


def test_upload_rejects_oversized_file(tmp_path):
    upload = UploadFile(filename="resume.txt", file=BytesIO(b"12345"))
    with pytest.raises(HTTPException) as error:
        _safe_save(upload, str(tmp_path), 4)
    assert error.value.status_code == 413
    assert not (tmp_path / "resume.txt").exists()

