#!/usr/bin/env python3
"""
WHY DAILY 증시노트 — data.json 정기 자동 갱신 스크립트

- API 키 없이 yfinance로 미국·한국 주요 지수, 나스닥100 선물(NQ=F),
  미국 10년물 국채금리(^TNX), 달러인덱스(DX-Y.NYB), 원·달러 환율(KRW=X),
  비트코인(BTC-USD), WTI 유가(CL=F), 금(GC=F), VIX(^VIX),
  국내 주요 종목, 미국 12테마 상장 종목 시세를 수집합니다.
- 선택 사항: 환경변수 ECOS_API_KEY가 설정되어 있으면 한국은행 ECOS API로
  한국 국고채 10년물 금리를 자동 갱신합니다.
- 코스피 야간선물, KRX 수동 항목, 공모주 일정 등은
  기존 data.json 값을 안전하게 보존합니다.
- NaN / 빈 응답 / 일시적 네트워크 오류 시 기존 정상 데이터를 덮어쓰지 않습니다.
"""

from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
import yfinance as yf

KST = timezone(timedelta(hours=9))
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT_DIR / "data.json"

# 1. 지수 심볼 매핑 (yfinance)
INDEX_SYMBOLS: Dict[str, str] = {
    "kospi": "^KS11",
    "kosdaq": "^KQ11",
    "sp500": "^GSPC",
    "ndx": "^NDX",
    "sox": "^SOX",
    "dji": "^DJI",
    "rut": "^RUT",
    "n225": "^N225",
    "sse": "000001.SS",
    # 코리아 밸류업은 무료 공개 티커가 변동 가능하므로 필요 시 ETF 티커 등으로 교체하세요.
    # 미지원 시 기존 data.json 값을 보존합니다.
}

# 2. 선물 심볼 매핑 (yfinance)
FUTURES_SYMBOLS: Dict[str, str] = {
    "nqf": "NQ=F",
}

# 2-1. 국내 선물/지수 연동 매핑 (Naver Finance JSON API, API 키 불필요)
# - k200f: 코스피200 선물 (FUT, 실시간/20분 지연 시세)
# - kq150f: 무료 미인증 선물 API 미제공으로 코스닥150 현물 지수(KQI150) 연동
NAVER_FUTURES_MAP: Dict[str, Tuple[str, str]] = {
    "k200f": ("FUT", "자동 갱신"),
    "kq150f": ("KQI150", "자동 갱신 (지수 연동)"),
}

NAVER_HEADERS: Dict[str, str] = {
    "User-Agent": "Mozilla/5.0 (compatible; WHY-DAILY-Bot/1.0; +https://github.com/LAREGO1/-why-daily-stocknote-)"
}

# 3. 매크로 자산 심볼 매핑
MACRO_SYMBOLS: Dict[str, str] = {
    "us10y": "^TNX",
    "dxy": "DX-Y.NYB",
    "usdkrw": "KRW=X",
    "btc": "BTC-USD",
    "wti": "CL=F",
    "gold": "GC=F",
    "vix": "^VIX",
}

# 4. 국내 종목 코스피(.KS) / 코스닥(.KQ) 심볼 매핑
KR_STOCK_SYMBOLS: Dict[str, str] = {
    "005930": "005930.KS",  # 삼성전자
    "000660": "000660.KS",  # SK하이닉스
    "005380": "005380.KS",  # 현대차
    "005935": "005935.KS",  # 삼성전자우
    "012330": "012330.KS",  # 현대모비스
    "000270": "000270.KS",  # 기아
    "277810": "277810.KQ",  # 레인보우로보틱스
    "108490": "108490.KQ",  # 로보티즈
    "034020": "034020.KS",  # 두산에너빌리티
    "012450": "012450.KS",  # 한화에어로스페이스
    "207940": "207940.KS",  # 삼성바이오로직스
}



def is_valid_number(val: Any) -> bool:
    if val is None:
        return False
    try:
        f = float(val)
        return math.isfinite(f)
    except (TypeError, ValueError):
        return False


def fetch_quote(symbol: str, period: str = "1mo") -> Optional[Tuple[float, float, float, List[float], Optional[float]]]:
    """
    반환값: (현재가, 전일대비, 등락률%, 최근 7개 종가 스파크라인, 최근 거래대금 추정치)
    실패하거나 NaN이면 None을 반환하여 기존 값을 보존합니다.
    """
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period=period, interval="1d", auto_adjust=False)
        if hist is None or hist.empty or "Close" not in hist:
            return None

        closes = [float(x) for x in hist["Close"].dropna().tolist() if is_valid_number(x)]
        if len(closes) < 2:
            return None

        last = closes[-1]
        prev = closes[-2]
        if prev == 0:
            return None

        diff = last - prev
        pct = (diff / prev) * 100.0
        spark = [round(x, 4) for x in closes[-7:]]

        trade_val_eok = None
        if "Volume" in hist:
            vols = hist["Volume"].dropna().tolist()
            if vols and is_valid_number(vols[-1]):
                vol = float(vols[-1])
                if vol > 0:
                    # 원화 기준 거래대금(억원) 추정: 종가 × 거래량 / 1e8
                    trade_val_eok = round((last * vol) / 1e8)

        return (last, diff, pct, spark, trade_val_eok)
    except Exception as exc:
        print(f"[SKIP] {symbol} 조회 실패: {exc}")
        return None


def _parse_num(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    try:
        cleaned = str(raw).replace(",", "").strip()
        val = float(cleaned)
        return val if math.isfinite(val) else None
    except (TypeError, ValueError):
        return None


def fetch_naver_index(item_code: str) -> Optional[Tuple[float, float, float, str]]:
    """
    Naver Finance 모바일 JSON API로 국내 선물/지수 시세 조회.
    반환값: (현재가, 전일대비, 등락률%, localTradedAt)
    """
    url = f"https://m.stock.naver.com/api/index/{item_code}/basic"
    try:
        res = requests.get(url, headers=NAVER_HEADERS, timeout=10)
        res.raise_for_status()
        payload = res.json()
        last = _parse_num(payload.get("closePrice"))
        diff = _parse_num(payload.get("compareToPreviousClosePrice"))
        pct = _parse_num(payload.get("fluctuationsRatio"))
        traded_at = str(payload.get("localTradedAt", ""))
        if last is None or diff is None or pct is None:
            return None
        return (last, diff, pct, traded_at)
    except Exception as exc:
        print(f"[SKIP] Naver {item_code} 조회 실패: {exc}")
        return None


def fetch_naver_kr10y() -> Optional[Tuple[float, float, float, List[float], str]]:
    """
    Naver Finance MarketIndex JSON API로 한국 국고채 10년물(KR10YT=RR) 실시간 금리 및 최근 7거래일 추이 조회.
    반환값: (금리%, 전일대비%p, 등락률%, 최근 7개 금리 스파크라인, localTradedAt)
    """
    detail_url = "https://m.stock.naver.com/front-api/marketIndex/productDetail?category=bond&reutersCode=KR10YT=RR"
    prices_url = "https://m.stock.naver.com/front-api/marketIndex/prices?category=bond&reutersCode=KR10YT=RR&page=1"
    try:
        res = requests.get(detail_url, headers=NAVER_HEADERS, timeout=10)
        res.raise_for_status()
        detail = res.json()
        if not detail.get("isSuccess"):
            return None
        result = detail.get("result") or {}
        last = _parse_num(result.get("closePrice"))
        diff = _parse_num(result.get("fluctuations"))
        pct = _parse_num(result.get("fluctuationsRatio"))
        traded_at = str(result.get("localTradedAt", ""))
        if last is None or diff is None or pct is None:
            return None

        # Sparkline: 최근 6거래일 종가 + 오늘 실시간 값 (오래된 순 -> 최신 순)
        spark: List[float] = []
        try:
            pres = requests.get(prices_url, headers=NAVER_HEADERS, timeout=10)
            pres.raise_for_status()
            pdata = pres.json()
            rows = pdata.get("result") or []
            hist_vals = []
            for row in rows:
                v = _parse_num(row.get("closePrice"))
                if v is not None:
                    hist_vals.append(round(v, 2))
            if hist_vals:
                spark = list(reversed(hist_vals[:6])) + [round(last, 2)]
        except Exception as exc:
            print(f"[WARN] Naver KR10YT=RR 일별 추이 조회 실패: {exc}")

        if not spark:
            spark = [round(last, 2)]

        return (last, diff, pct, spark, traded_at)
    except Exception as exc:
        print(f"[SKIP] Naver KR10YT=RR 조회 실패: {exc}")
        return None


def fetch_ecos_kr10y(api_key: str) -> Optional[Tuple[float, float, float, List[float]]]:
    """
    한국은행 ECOS API로 국고채 10년물 금리 조회 (선택 사항).
    통계표코드 817Y002 (시장금리(일별)), 항목코드 010210000 (국고채 10년)
    """
    try:
        end = datetime.now(KST)
        start = end - timedelta(days=20)
        url = (
            f"https://ecos.bok.or.kr/api/StatisticSearch/{api_key}/json/kr/1/30/"
            f"817Y002/D/{start.strftime('%Y%m%d')}/{end.strftime('%Y%m%d')}/010210000"
        )
        res = requests.get(url, timeout=15)
        res.raise_for_status()
        payload = res.json()
        rows = payload.get("StatisticSearch", {}).get("row", [])
        vals = [float(r["DATA_VALUE"]) for r in rows if is_valid_number(r.get("DATA_VALUE"))]
        if len(vals) < 2:
            return None
        last, prev = vals[-1], vals[-2]
        if prev == 0:
            return None
        diff = last - prev
        pct = (diff / prev) * 100.0
        return (last, diff, pct, [round(x, 3) for x in vals[-7:]])
    except Exception as exc:
        print(f"[SKIP] ECOS 한국 10년물 조회 실패: {exc}")
        return None


def fmt_sign(val: float, decimals: int = 2, suffix: str = "") -> str:
    sign = "+" if val > 0 else ""
    return f"{sign}{val:,.{decimals}f}{suffix}"


def main() -> None:
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"data.json을 찾을 수 없습니다: {DATA_PATH}")

    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data: Dict[str, Any] = json.load(f)

    updated_count = 0

    # 1. 지수 갱신
    for idx in data.get("indices", []):
        sym = INDEX_SYMBOLS.get(idx.get("id", ""))
        if not sym:
            continue
        q = fetch_quote(sym)
        if not q:
            continue
        last, diff, pct, _, _ = q
        idx["value"] = f"{last:,.2f}"
        idx["change"] = fmt_sign(diff, 2)
        idx["pct"] = round(pct, 2)
        idx["isAnchor"] = True
        updated_count += 1
        print(f"[OK] 지수 {idx['name']} ({sym}): {idx['value']} ({idx['pct']:+.2f}%)")

    # 2. 선물 갱신 (NQ=F + Naver 국내 선물/지수 연동)
    for fut in data.get("futures", []):
        fid = fut.get("id", "")
        if fid in NAVER_FUTURES_MAP:
            item_code, badge_label = NAVER_FUTURES_MAP[fid]
            nq = fetch_naver_index(item_code)
            if not nq:
                continue
            last, diff, pct, _ = nq
            fut["value"] = f"{last:,.2f}"
            fut["change"] = fmt_sign(diff, 2)
            fut["pct"] = round(pct, 2)
            fut["badge"] = badge_label
            updated_count += 1
            print(f"[OK] 선물 {fut['name']} (Naver {item_code}): {fut['value']} ({fut['pct']:+.2f}%)")
            continue

        sym = FUTURES_SYMBOLS.get(fid)
        if not sym:
            continue
        q = fetch_quote(sym)
        if not q:
            continue
        last, diff, pct, _, _ = q
        fut["value"] = f"{last:,.2f}"
        fut["change"] = fmt_sign(diff, 2)
        fut["pct"] = round(pct, 2)
        fut["badge"] = "자동 갱신"
        updated_count += 1
        print(f"[OK] 선물 {fut['name']} ({sym}): {fut['value']} ({fut['pct']:+.2f}%)")

    # 3. 매크로 자산 갱신
    for asset in data.get("macroAssets", []):
        aid = asset.get("id", "")
        if aid == "kr10y":
            nk = fetch_naver_kr10y()
            if nk:
                last, diff, pct, spark, _ = nk
                asset["cat"] = "채권 · KR10YT=RR"
                asset["value"] = f"{last:.2f}%"
                asset["numericVal"] = round(last, 2)
                asset["change"] = fmt_sign(diff, 2, "%p")
                asset["pct"] = round(pct, 2)
                if len(spark) >= 2:
                    asset["spark"] = spark
                    asset["range"] = f"{min(spark):.2f}% ~ {max(spark):.2f}%"
                asset["isAnchor"] = True
                updated_count += 1
                print(f"[OK] Naver 한국 10년물 (KR10YT=RR): {asset['value']} ({asset['change']}, {asset['pct']:+.2f}%)")
                continue

            ecos_key = os.environ.get("ECOS_API_KEY", "").strip()
            if ecos_key:
                eq = fetch_ecos_kr10y(ecos_key)
                if eq:
                    last, diff, pct, spark = eq
                    asset["value"] = f"{last:.2f}%"
                    asset["numericVal"] = round(last, 2)
                    asset["change"] = fmt_sign(diff, 2, "%p")
                    asset["pct"] = round(pct, 2)
                    asset["spark"] = spark
                    asset["isAnchor"] = True
                    updated_count += 1
                    print(f"[OK] ECOS 한국 10년물: {asset['value']} ({asset['change']})")
            continue

        sym = MACRO_SYMBOLS.get(aid)
        if not sym:
            continue
        q = fetch_quote(sym)
        if not q:
            continue
        last, diff, pct, spark, _ = q

        if aid == "us10y":
            # ^TNX는 이미 4.18처럼 퍼센트 단위인 경우와 41.8인 경우가 있어 보정
            val = last / 10.0 if last > 15 else last
            dv = diff / 10.0 if last > 15 else diff
            asset["value"] = f"{val:.2f}%"
            asset["numericVal"] = round(val, 2)
            asset["change"] = fmt_sign(dv, 2, "%p")
            asset["spark"] = [round(x / 10.0 if x > 15 else x, 2) for x in spark]
        elif aid == "usdkrw":
            asset["value"] = f"{last:,.1f}원"
            asset["numericVal"] = round(last, 1)
            asset["change"] = fmt_sign(diff, 1, "원")
            asset["spark"] = [round(x, 1) for x in spark]
        elif aid == "btc":
            asset["value"] = f"${last:,.0f}"
            asset["numericVal"] = round(last, 0)
            asset["change"] = f"{'+' if diff > 0 else '-'}${abs(diff):,.0f}"
            asset["spark"] = [round(x, 0) for x in spark]
        elif aid == "wti":
            asset["value"] = f"${last:,.2f}"
            asset["numericVal"] = round(last, 2)
            asset["change"] = f"{'+' if diff > 0 else '-'}${abs(diff):,.2f}"
            asset["spark"] = [round(x, 2) for x in spark]
        elif aid == "gold":
            asset["value"] = f"${last:,.1f}"
            asset["numericVal"] = round(last, 1)
            asset["change"] = f"{'+' if diff > 0 else '-'}${abs(diff):,.1f}"
            asset["spark"] = [round(x, 1) for x in spark]
        else:
            asset["value"] = f"{last:,.2f}"
            asset["numericVal"] = round(last, 2)
            asset["change"] = fmt_sign(diff, 2)
            asset["spark"] = [round(x, 2) for x in spark]

        asset["pct"] = round(pct, 2)
        asset["isAnchor"] = True
        updated_count += 1
        print(f"[OK] 매크로 {asset['label']} ({sym}): {asset['value']} ({asset['pct']:+.2f}%)")

    # 4. 국내 종목 갱신
    for stock in data.get("krStocks", []):
        sym = KR_STOCK_SYMBOLS.get(stock.get("id", ""))
        if not sym:
            continue
        q = fetch_quote(sym)
        if not q:
            continue
        last, _, pct, _, trade_val_eok = q
        stock["price"] = int(round(last))
        stock["pct"] = round(pct, 2)
        stock["priceAnchor"] = True
        stock["pctAnchor"] = True
        if trade_val_eok and trade_val_eok > 0:
            stock["tradeValEok"] = int(trade_val_eok)
        updated_count += 1
        print(f"[OK] 국내 {stock['name']} ({sym}): {stock['price']:,}원 ({stock['pct']:+.2f}%)")

    # 5. 미국 12테마 전광판 갱신 (stocks + extras)
    for theme in data.get("usThemes", []):
        for bucket in ("stocks", "extras"):
            for stock in theme.get(bucket, []):
                ticker = stock.get("ticker", "").strip().upper()
                if not ticker or stock.get("isPrivate"):
                    continue
                q = fetch_quote(ticker)
                if not q:
                    continue
                last, _, pct, _, _ = q
                stock["price"] = round(last, 2)
                stock["pct"] = round(pct, 2)
                updated_count += 1
                print(f"[OK] 미국 {theme['name']} / {stock['name']} ({ticker}): ${stock['price']:.2f} ({stock['pct']:+.2f}%)")

    # 메타데이터 갱신 (최소 1건 이상 성공 시)
    if updated_count > 0:
        now_kst = datetime.now(KST)
        data.setdefault("meta", {})
        data["meta"]["referenceDate"] = now_kst.strftime("%Y-%m-%d")
        data["meta"]["updatedAt"] = now_kst.strftime("%Y.%m.%d %H:%M KST")
        data["meta"]["dataMode"] = "live_scheduled_json"

        with open(DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"\n총 {updated_count}개 항목 갱신 완료 -> {DATA_PATH}")
    else:
        print("\n갱신된 항목이 없어 기존 data.json을 그대로 유지했습니다.")


if __name__ == "__main__":
    main()
