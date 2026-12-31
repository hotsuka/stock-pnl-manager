"""
pytest設定ファイル
テスト用のフィクスチャを定義します
"""

import os
import shutil
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

import config as app_config

# テストは一時フォルダだけを使う。
# create_app() の後で app.config を書き換えても DB の接続先は変わらないため、
# どの設定名でアプリを作っても本物の data/ と backups/ に届かないよう、
# 最初の create_app() より前に設定クラスそのものを差し替える。
TEST_DIR = Path(tempfile.mkdtemp(prefix="stock_pnl_test_"))
TEST_DB_URI = f"sqlite:///{(TEST_DIR / 'test.db').as_posix()}"

os.environ["DATABASE_URL"] = TEST_DB_URI
for _cls in set(app_config.config.values()) | {app_config.Config}:
    _cls.SQLALCHEMY_DATABASE_URI = TEST_DB_URI
    _cls.UPLOAD_FOLDER = TEST_DIR / "uploads"
    _cls.BACKUP_DIR = TEST_DIR / "backups"
    _cls.AUTO_BACKUP_ENABLED = False
    _cls.SCREENER_DB_PATH = ""

from app import create_app, db  # noqa: E402
from app.models import Dividend, Holding, RealizedPnl, Transaction  # noqa: E402


def pytest_sessionfinish(session, exitstatus):
    """テストで作った一時フォルダを消す"""
    shutil.rmtree(TEST_DIR, ignore_errors=True)


@pytest.fixture(scope="session")
def app():
    """
    テスト用のFlaskアプリケーションを作成
    """
    os.environ["TESTING"] = "1"

    app = create_app("testing")
    app.config.update({"TESTING": True, "WTF_CSRF_ENABLED": False})

    with app.app_context():
        # 実際の接続先が一時DBであることを確かめてから、テーブルを作る
        assert Path(db.engine.url.database) == TEST_DIR / "test.db"
        db.create_all()

    yield app

    with app.app_context():
        db.session.remove()
        db.engine.dispose()

    os.environ.pop("TESTING", None)


@pytest.fixture(scope="function")
def client(app):
    """
    テスト用のFlaskクライアントを作成
    """
    return app.test_client()


@pytest.fixture(scope="function")
def db_session(app):
    """
    各テスト関数ごとに新しいデータベースセッションを作成
    テスト終了後にロールバック
    """
    with app.app_context():
        # テストデータをクリア
        db.session.remove()
        db.drop_all()
        db.create_all()

        yield db.session

        # テスト後にクリーンアップ
        db.session.remove()


@pytest.fixture
def sample_transactions(db_session):
    """
    サンプル取引データを作成
    """
    transactions = [
        Transaction(
            transaction_date=date(2024, 1, 10),
            ticker_symbol="1475",
            security_name="iシェアーズ TOPIXコアETF",
            transaction_type="BUY",
            quantity=100,
            unit_price=2000.0,
            currency="JPY",
            commission=100.0,
            settlement_amount=200100.0,
        ),
        Transaction(
            transaction_date=date(2024, 2, 15),
            ticker_symbol="AAPL",
            security_name="Apple Inc.",
            transaction_type="BUY",
            quantity=10,
            unit_price=180.0,
            currency="USD",
            commission=5.0,
            settlement_amount=26705.0,  # 1,800 USD * 150 JPY/USD + 手数料
        ),
        Transaction(
            transaction_date=date(2024, 3, 20),
            ticker_symbol="1475",
            security_name="iシェアーズ TOPIXコアETF",
            transaction_type="SELL",
            quantity=50,
            unit_price=2100.0,
            currency="JPY",
            commission=50.0,
            settlement_amount=104950.0,
        ),
    ]

    for t in transactions:
        db_session.add(t)

    db_session.commit()

    return transactions


@pytest.fixture
def sample_holdings(db_session):
    """
    サンプル保有銘柄データを作成
    """
    holdings = [
        Holding(
            ticker_symbol="1475",
            security_name="iシェアーズ TOPIXコアETF",
            total_quantity=50,
            average_cost=2000.0,
            total_cost=100050.0,
            currency="JPY",
            current_price=2150.0,
            current_value=107500.0,
            unrealized_pnl=7450.0,
            unrealized_pnl_pct=7.45,
            day_change_pct=2.38,
        ),
        Holding(
            ticker_symbol="AAPL",
            security_name="Apple Inc.",
            total_quantity=10,
            average_cost=180.0,
            total_cost=26705.0,
            currency="USD",
            current_price=190.0,
            current_value=28500.0,
            unrealized_pnl=1795.0,
            unrealized_pnl_pct=6.72,
            day_change_pct=1.05,
        ),
    ]

    for h in holdings:
        db_session.add(h)

    db_session.commit()

    return holdings


@pytest.fixture
def sample_realized_pnl(db_session):
    """
    サンプル実現損益データを作成
    """
    realized = [
        RealizedPnl(
            ticker_symbol="1475",
            sell_date=date(2024, 3, 20),
            quantity=50,
            average_cost=2000.0,
            sell_price=2100.0,
            realized_pnl=4900.0,
            realized_pnl_pct=4.90,
            currency="JPY",
        )
    ]

    for r in realized:
        db_session.add(r)

    db_session.commit()

    return realized


@pytest.fixture
def sample_dividends(db_session):
    """
    サンプル配当データを作成
    """
    dividends = [
        Dividend(
            ticker_symbol="AAPL",
            ex_dividend_date=date(2024, 5, 15),
            payment_date=date(2024, 5, 25),
            dividend_amount=0.24,
            quantity_held=10,
            total_dividend=360.0,  # 0.24 * 10 * 150 JPY/USD (JPY換算済み)
            currency="USD",
            source="manual",
        )
    ]

    for d in dividends:
        db_session.add(d)

    db_session.commit()

    return dividends
