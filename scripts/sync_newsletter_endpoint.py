"""기존 Apps Script 주소에도 현재 공개 뉴스 JSON을 그대로 제공한다."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = PROJECT_ROOT / "docs" / "data" / "latest.json"
LEGACY_PATH = PROJECT_ROOT / "docs" / "Aiproject" / "data" / "latest.json"


def sync_endpoint(source: Path = SOURCE_PATH, destination: Path = LEGACY_PATH) -> None:
    content = source.read_bytes()
    payload = json.loads(content)
    if not isinstance(payload, dict) or not isinstance(payload.get("articles"), list):
        raise ValueError("공개 뉴스의 기사 목록이 올바르지 않습니다.")
    generated_at = payload.get("generated_at")
    if not isinstance(generated_at, str):
        raise ValueError("공개 뉴스의 생성 시각이 없습니다.")
    datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)


if __name__ == "__main__":
    sync_endpoint()
    print("기존 뉴스레터 주소의 데이터를 최신 공개 JSON과 동기화했습니다.")
