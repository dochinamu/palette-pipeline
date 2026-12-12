import os

os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "SERVICEKEY")

from tests.fakes import FakeSession
from tools import image_host


def test_creates_bucket_then_uploads(tmp_path):
    png = tmp_path / "1202-problem.png"
    from PIL import Image
    Image.new("RGB", (10, 12), "white").save(png)
    s = FakeSession([("GET", "/storage/v1/bucket/pipeline-cards", 404, {"message": "not found"}),
                     ("POST", "/storage/v1/bucket", 200, {"name": "pipeline-cards"}),
                     ("POST", "/storage/v1/object/pipeline-cards/week-20261202/1202-problem.jpg", 200, {"Key": "x"}),
                     ("HEAD", "/object/public/pipeline-cards/", 200, {})])
    url = image_host.upload(png, "week-20261202/1202-problem.png", session=s)
    assert url == ("https://fztcakiphhlledxaxtin.supabase.co/storage/v1/object/public/"
                   "pipeline-cards/week-20261202/1202-problem.jpg")
    create = next(c for c in s.calls if c[0] == "POST" and c[1].endswith("/storage/v1/bucket"))
    assert create[2]["json"]["public"] is True
    up = next(c for c in s.calls if "/object/pipeline-cards/" in c[1])
    assert up[2]["headers"]["x-upsert"] == "true" and up[2]["headers"]["Content-Type"] == "image/jpeg"


def test_error_hides_key(tmp_path):
    png = tmp_path / "a.png"
    from PIL import Image
    Image.new("RGB", (4, 4)).save(png)
    s = FakeSession([("GET", "/storage/v1/bucket/", 200, {}),
                     ("POST", "/storage/v1/object/", 403, {"message": "denied SERVICEKEY"})])
    try:
        image_host.upload(png, "w/a.png", session=s)
        assert False
    except SystemExit as e:
        assert "SERVICEKEY" not in str(e)
