"""Build a DOTS-only, no-send follow-up from a pinned WORK comparison JSON."""
import argparse
import hashlib
import hmac
import re
import json
from html import escape
from pathlib import Path

from work_comparable_evidence import attach

RAW = "f17f52844fbde0adf06aaa33e8447dbf5e7c6966d17fbf16e0eda5defc1ccaf8"
PROOF = "26ad93271b8ebd961a27f29b979ee31b86eee079ff46e178aa186ec21ee8b90d"
DOTS = "689e43d075244d8351fc151c7c7cf553658d4aad"
NEXTGEN = "d61f0912dba95361e2ab8a04149a0114b6c8c1d9"

def checked_report(source):
    expected = {"asof": "20261210", "raw_sha256": RAW, "proof_sha256": PROOF,
                "dots_commit": DOTS, "nextgen_commit": NEXTGEN, "payloads": 120, "sessions": 60,
                "telegram_sends": 0, "new_krx_requests": 0, "new_dart_requests": 0}
    if any(type(source.get(k)) is not type(v) or source[k] != v for k, v in expected.items()):
        raise ValueError("WORK_COMPARISON_PROVENANCE_MISMATCH")
    return attach(source)

LABELS = {
    "RECONFIRM_SUPPORT_WITHOUT_INVALIDATION": "기존 지지 구조가 무효화되지 않았는지 재확인",
    "CONFIRM_INDEPENDENT_SIGNAL_INTERSECTION": "거래대금·상대강도와 가격 신호의 교차 확인",
    "CALCULATE_FRESH_NONCHASE_BAND_AND_RISK_AT_MOST_5PCT": "새 진입범위와 구조손절 계산, 위험 5% 이내 및 추격 금지",
    "RECOMPUTE_BAND_AFTER_SUPPORT_RECHECK": "지지 재확인 후 진입범위 재산출",
    "WAIT_FOR_NEW_CONFIRMED_SUPPORT": "새 지지 구조가 확인될 때까지 관찰",
    "ONLY_REVIEW_FRESH_BAND_IF_RISK_AT_MOST_5PCT": "새 범위 상단 기준 구조손절 위험 5% 이내일 때만 검토",
    "NO_CHASE_AND_OUTSIDE_NEW_BAND_PASS": "추격 금지, 새 범위 미도달 시 PASS",
    "FRESH_OFFICIAL_CLOSE": "신규 공식 종가 확인",
    "VERIFY_RESTRICTIONS_RIGHTS_AND_DUPLICATE": "거래 제한·권리변동·20거래일 중복 확인",
    "INDEPENDENT_FINANCE_REQUIRED": "독립 재무 심사 필요",
}
AXES = {"structure": "가격 구조", "turnover": "거래대금", "relative_strength": "상대강도"}

def render(result):
    escape_html = lambda x: escape(str(x))
    groups = []
    names = {r["code"]:r.get("name",r["code"]) for r in result["rows"]}
    for g in result["diagnostic_rank_groups"]:
        axes = ", ".join(AXES[k] for k in g["evidence"])
        lines = "".join(f'<li>{r["diagnostic_rank"]}위 {escape_html(names[r["code"]])} ({escape_html(r["code"])}) · {r["diagnostic_points"]:g}/{g["denominator"]}</li>' for r in g["rows"])
        groups.append(f'<h3>{escape_html(g["classification"])} · {escape_html(axes)}</h3><ol>{lines}</ol>')
    cards = []
    for label, rows in (("기존 WATCH", [r for r in result["rows"] if r["ultimate"] == "WATCH"]),
                        ("독립 WATCH", result["independent_watch_rows"])):
        cards.append(f"<h2>{label}</h2>")
        for row in rows:
            checks = "".join(f"<li>{LABELS[c]}</li>" for c in row["next_check"]["conditions"])
            cards.append(f'<details><summary>{escape_html(row["name"])} ({escape_html(row["code"])})</summary><ul>{checks}</ul></details>')
    return ('<!doctype html><html lang="ko"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>ULTIMATE WATCH 후속 조건</title><style>body{font:16px/1.55 system-ui,sans-serif;margin:auto;max-width:42rem;padding:1rem;color:#172936;background:#f5f8fb}section,details{background:white;padding:.75rem;margin:.55rem 0;border:1px solid #dce4ec;border-radius:.5rem}h1{font-size:1.55rem}summary{cursor:pointer}a{overflow-wrap:anywhere}</style>"
        "<h1>ULTIMATE WATCH 후속 조건</h1><p><strong>12월 10일 비교 결과 · 연구용 · 매수 승인 아님</strong></p>"
        "<p>이전 진입범위는 재사용하지 않습니다. 분할매수 금지, 미도달 PASS를 유지합니다.</p>"
        "<section><h2>동일 근거 내 부분 기술 순위</h2>"
        "<p>동일 분류와 근거 항목을 가진 종목끼리만 표시합니다. CAN SLIM·SEPA·VCP에 별도 가점이 없고, 재무·업종 미확인은 최종 점수에 반영하지 않습니다.</p>"
        + ("".join(groups) or "<p>같은 근거를 갖춘 비교 집단이 없습니다.</p>")
        + "</section>" + "".join(cards)
        + '<p><a href="https://github.com/shdmfpsj-beep/krx-auto-scanner/commit/5217810a1ca1ce6eed51c71feb6a5649f8ff042c">WORK 비교 코드·출처</a></p></html>')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work-json", type=Path, required=True)
    p.add_argument("--comparison-sha256", required=True, help="SHA-256 recorded from the verified upstream comparison")
    p.add_argument("--out", type=Path, required=True)
    a=p.parse_args()
    data=a.work_json.read_bytes()
    if not re.fullmatch("[0-9a-f]{64}",a.comparison_sha256) or not hmac.compare_digest(hashlib.sha256(data).hexdigest(),a.comparison_sha256):
        raise ValueError("WORK_COMPARISON_SHA256_MISMATCH")
    result=checked_report(json.loads(data))
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"followup.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    (a.out/"watch-followup.html").write_text(render(result),encoding="utf-8")

if __name__ == "__main__":
    main()
