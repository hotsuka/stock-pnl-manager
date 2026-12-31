"""テストが本物の DB とバックアップに届かないことの確認"""

from pathlib import Path

import pytest

from app import create_app, db

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("name", [None, "development", "production", "testing"])
def test_create_app_never_points_to_real_data(name):
    app = create_app(name)
    with app.app_context():
        assert not Path(db.engine.url.database).is_relative_to(ROOT)
    assert not Path(app.config["BACKUP_DIR"]).is_relative_to(ROOT)
    assert not Path(app.config["UPLOAD_FOLDER"]).is_relative_to(ROOT)
    assert app.config["AUTO_BACKUP_ENABLED"] is False
