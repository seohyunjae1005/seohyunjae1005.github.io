"""기술·산업 동향 목록에서 반복되는 단순 거래 공시를 제외한다."""

import re
import unicodedata


def is_routine_disclosure(article: dict) -> bool:
    """ASML의 주간 자사주 거래내역만 제외하며 신규 정책·실적은 보존한다.

    날짜가 다른 거래내역은 중복 기사가 아니라 별개의 공시다. 제목 기반
    중복 제거를 넓히는 대신, 동향 목록의 수집 범위에서 명시적으로 제외한다.
    """
    if str(article.get("company") or "").casefold() != "asml":
        return False
    title = unicodedata.normalize("NFKC", str(article.get("title") or "")).casefold()
    return bool(re.search(
        r"\breports?\s+transactions?\b.*\bshare[\s-]+(?:buyback|repurchase)\b",
        title,
    ))
