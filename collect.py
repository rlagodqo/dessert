"""네이버 검색량을 모아 data.json을 만든다. 표준 라이브러리만 사용."""
import base64, hashlib, hmac, json, os, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

# 추적할 디저트: 여기만 고치면 됨
KEYWORDS = ["과일 찹쌀떡", "머랭롤", "칸쵸 호빵", "슈톨렌", "두쫀쿠", "버터떡", "말차시루", "파블로바"]
E = os.environ

def call(url, headers, body=None):
    req = urllib.request.Request(url, data=body and json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def volume(kw):  # 검색광고 키워드도구: 최근 30일 검색수
    ts, path = str(int(time.time() * 1000)), "/keywordstool"
    sign = hmac.new(E["AD_SECRET"].encode(), f"{ts}.GET.{path}".encode(), hashlib.sha256).digest()
    key = kw.replace(" ", "").upper()
    q = urllib.parse.urlencode({"hintKeywords": key, "showDetail": 1})
    res = call(f"https://api.searchad.naver.com{path}?{q}", {
        "X-Timestamp": ts, "X-API-KEY": E["AD_KEY"], "X-Customer": E["AD_CUSTOMER"],
        "X-Signature": base64.b64encode(sign).decode()})
    num = lambda v: 5 if isinstance(v, str) else v  # "< 10"은 5로 계산
    for row in res["keywordList"]:
        if row["relKeyword"] == key:
            return num(row["monthlyPcQcCnt"]), num(row["monthlyMobileQcCnt"])
    return 0, 0

def trend(kw, start, end):  # 데이터랩(API HUB): 일별 상대 지수
    res = call("https://naverapihub.apigw.ntruss.com/search-trend/v1/search", {
        "X-NCP-APIGW-API-KEY-ID": E["HUB_ID"], "X-NCP-APIGW-API-KEY": E["HUB_SECRET"],
        "Content-Type": "application/json"},
        {"startDate": str(start), "endDate": str(end), "timeUnit": "date",
         "keywordGroups": [{"groupName": kw, "keywords": [kw, kw.replace(" ", "")]}]})
    got = {d["period"]: d["ratio"] for d in res["results"][0]["data"]}
    return [got.get(str(start + timedelta(i)), 0) for i in range((end - start).days + 1)]

today = datetime.now(timezone(timedelta(hours=9))).date()
try:
    with open("data.json", encoding="utf-8") as f:
        old = {x["name"]: x for x in json.load(f)["items"]}
except FileNotFoundError:
    old = {}
items = []
for kw in KEYWORDS:
    pc, mobile = volume(kw)
    ratios = trend(kw, today - timedelta(30), today - timedelta(1))
    scale = (pc + mobile) / (sum(ratios) or 1)
    last, prev = sum(ratios[-7:]), sum(ratios[-14:-7])
    first = old.get(kw, {}).get("first", str(today))
    items.append({"name": kw, "pc": pc, "mobile": mobile, "total": pc + mobile,
                  "daily": [round(r * scale) for r in ratios],
                  "rise": round((last / prev - 1) * 100) if prev else 0,
                  "first": first, "isNew": bool(old) and (today - datetime.fromisoformat(first).date()).days < 14})
    time.sleep(0.5)
with open("data.json", "w", encoding="utf-8") as f:
    json.dump({"updated": str(today), "items": items}, f, ensure_ascii=False)
