"""Module kết nối Neon PostgreSQL an toàn cho Data Analyst (DA).

Đọc thông tin kết nối từ file `.env` ở thư mục gốc của repo (không hardcode mật khẩu).
Mặc định mở phiên ở chế độ chỉ đọc (`read_only=True`) để bảo vệ các bảng dùng chung với DE.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd
import psycopg
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_PATH = PROJECT_ROOT / ".env"

REQUIRED_ENV_VARS = ("PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD")


def load_db_env(env_path: Path | str = ENV_PATH) -> None:
    """Nạp biến môi trường từ file `.env` cục bộ (nếu tồn tại)."""
    load_dotenv(dotenv_path=env_path, override=False)


def get_connection(read_only: bool = True) -> psycopg.Connection[Any]:
    """Tạo kết nối tới Neon PostgreSQL.

    Args:
        read_only: Mặc định True (chỉ đọc) để tránh vô tình sửa/xóa bảng gốc của DE.
    """
    load_db_env()

    missing = [var for var in REQUIRED_ENV_VARS if not os.getenv(var)]
    if missing:
        raise EnvironmentError(
            f"Thiếu biến môi trường kết nối PostgreSQL: {', '.join(missing)}. "
            "Hãy tạo file `.env` ở thư mục gốc dựa trên `.env.example`."
        )

    conn = psycopg.connect(
        host=os.environ["PGHOST"],
        port=int(os.environ["PGPORT"]),
        dbname=os.environ["PGDATABASE"],
        user=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        sslmode=os.getenv("PGSSLMODE", "require"),
        channel_binding=os.getenv("PGCHANNELBINDING", "require"),
        connect_timeout=int(os.getenv("PGCONNECT_TIMEOUT", "20")),
    )
    if read_only:
        conn.read_only = True
    return conn


def query_df(
    sql: str,
    params: Sequence[Any] | Mapping[str, Any] | None = None,
) -> pd.DataFrame:
    """Thực thi truy vấn SELECT (chỉ đọc) và trả về pandas DataFrame."""
    with get_connection(read_only=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            if cur.description is None:
                return pd.DataFrame()
            columns = [col.name for col in cur.description]
            rows = cur.fetchall()
    return pd.DataFrame(rows, columns=columns)


def query_sql_file(
    sql_path: Path | str,
    params: Sequence[Any] | Mapping[str, Any] | None = None,
) -> pd.DataFrame:
    """Đọc file `.sql` và thực thi truy vấn chỉ đọc, trả về DataFrame."""
    sql_text = Path(sql_path).read_text(encoding="utf-8")
    return query_df(sql_text, params=params)
