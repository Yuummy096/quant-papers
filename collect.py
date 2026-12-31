"""한국·미국 주식 논문을 모아 새 논문과 주제 추세를 data/ 에 저장한다. 매일 GitHub Actions가 실행."""
import calendar, datetime as dt, hashlib, html, json, os, pathlib, re, sys, time
import xml.etree.ElementTree as ET
from collections import Counter
import requests

START = 2024                      # 추세 비교의 기준 연도
ARXIV = "https://export.arxiv.org/api/query"
OPENALEX = "https://api.openalex.org/works"
DATA = pathlib.Path(__file__).parent / "data"
WAIT, RETRY = {"arxiv": 3.5, "openalex": 0.15}, 10

QFIN = " OR ".join("cat:q-fin." + c for c in "CP GN MF PM PR RM ST TR".split())
JOURNALS = "0022-1082|0304-405X|0893-9454|0022-1090|1572-3097|1469-7688|0095-4918|1386-4181|0378-4266|0927-5398|0960-1627|0949-2984|0270-7314|1074-1240|0015-198X|1479-8409|2640-3943|1460-1559|1350-486X|1945-497X"
KOREAN = "1229-0351|2713-6531|1229-988X|2713-6647"          # 재무연구, 선물연구

rx = lambda s: re.compile(s, re.I)
EQUITY = rx(r"\b(stocks?|equit(y|ies)|s&p 500|nasdaq|crsp|nyse|shareholder|earnings|kospi|kosdaq|a-shares?|analysts?)\b|주식|주가|코스피|코스닥")
ALPHA = rx(r"anomal|cross-section|predict\w* (stock |equity |future |next|the cross|return)|return predict|long[- ]short|sharpe|alpha\b|abnormal return|momentum|reversal|mispric|drift|factor (model|invest|premi|return)|trading (strateg|signal|rule)|excess return|outperform|risk premi|초과수익|모멘텀|이상현상")
CRYPTO = rx(r"\b(bitcoin|crypto|ethereum|defi|polymarket|stablecoin|perpetual)")
COST = rx(r"transaction cost|trading cost|after cost|net of|bps|basis points|거래비용")
OOS = rx(r"out[- ]of[- ]sample|walk[- ]forward|holdout|pre-?regist|표본\s?외")
TOPICS = {k: rx(v) for k, v in {
 "LLM·생성형 AI": r"large language model|\bllms?\b|chatgpt|\bgpt-?\d|generative ai|foundation model|거대\s?언어|생성형",
 "AI 에이전트": r"multi-?agent|agentic|(ai|llm|autonomous|language model) agents?",
 "딥러닝": r"deep learning|neural network|transformer|\blstm\b|graph neural|diffusion model|딥러닝|신경망",
 "머신러닝 일반": r"machine learning|random forest|xgboost|gradient boost|lightgbm|머신러닝|기계\s?학습",
 "강화학습": r"reinforcement learning|q-learning|강화\s?학습",
 "텍스트·감성분석": r"sentiment|textual analysis|natural language|\bnlp\b|감성|텍스트\s?(분석|마이닝)",
 "팩터·이상현상": r"factor (model|invest|premi|zoo)|anomal(y|ies)|cross-section|팩터|이상\s?현상|횡단면",
 "모멘텀·추세추종": r"momentum|trend[- ]following|모멘텀|추세\s?추종",
 "평균회귀·페어": r"mean[- ]rever|pairs? trading|statistical arbitrage|평균\s?회귀",
 "국면 전환": r"regime|markov[- ]switching|hidden markov|국면|마코프",
 "변동성 모형": r"volatility (forecast|model|predict)|realized volatility|\bgarch\b|stochastic volatility|rough volatility|변동성\s?(예측|모형)",
 "옵션·파생 가격": r"option pric|implied volatility|derivatives? pric|volatility surface|옵션\s?가격|내재\s?변동성",
 "포트폴리오 최적화": r"portfolio (optimi[sz]|selection|allocation|construction)|mean-variance|risk parity|포트폴리오\s?(최적|선택|구성)",
 "ETF": r"\betfs?\b|exchange[- ]traded fund|leveraged fund|상장지수",
 "미시구조·체결": r"microstructure|limit order|order (book|flow)|market mak|optimal execution|market impact|price impact|high-frequency trad|호가|고빈도",
 "꼬리위험": r"value[- ]at[- ]risk|expected shortfall|tail risk|systemic risk|꼬리\s?위험",
 "백테스트 검증": r"backtest|data[- ]snooping|multiple testing|p-hacking|deflated sharpe|look-?ahead bias|백테스트|과최적화",
 "공매도·개인투자자": r"short[- ]sell|retail (investor|trad)|investor attention|공매도|개인\s?투자자",
}.items()}

S = requests.Session()
S.headers["User-Agent"] = "quant-papers/1.0 (+https://github.com/yuummy096/quant-papers)"
_last = {}


def get(src, url, params, headers=None):
    err = ""
    for i in range(6):
        time.sleep(max(0, WAIT[src] - (time.time() - _last.get(src, 0))))
        try:
            r = S.get(url, params=params, headers=headers, timeout=120)
            _last[src] = time.time()
            if r.status_code == 200:
                return r
            err = f"HTTP {r.status_code}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as e:
            err = type(e).__name__
        time.sleep(RETRY * 2 ** i)
    raise RuntimeError(f"{src}: {err}")


clean = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip()
key = lambda t: hashlib.sha1(re.sub(r"[\W_]+", "", t.lower()).encode()).hexdigest()[:12]


def arxiv(today):
    ns = {"a": "http://www.w3.org/2005/Atom", "o": "http://a9.com/-/spec/opensearch/1.1/"}
    for y in range(START, today.year + 1):
        for m in (1, 4, 7, 10):
            if dt.date(y, m, 1) > today:
                return
            end = f"{y}{m + 2:02d}{calendar.monthrange(y, m + 2)[1]}2359"
            q, start, total = f"({QFIN}) AND submittedDate:[{y}{m:02d}010000 TO {end}]", 0, None
            while total is None or start < total:
                for _ in range(5):                      # 가끔 빈 페이지가 와서 다시 요청
                    root = ET.fromstring(get("arxiv", ARXIV, dict(search_query=q, start=start, max_results=500, sortBy="submittedDate", sortOrder="ascending")).content)
                    n, es = int(root.findtext("o:totalResults", "0", ns)), root.findall("a:entry", ns)
                    if es:
                        break
                    time.sleep(RETRY)
                if not es:
                    if (today - dt.date(y, m, 1)).days < 7:
                        break                           # 분기 첫 주에는 아직 없을 수 있다
                    raise RuntimeError(f"arxiv: 빈 응답 {y}-{m:02d}")
                total = n
                for e in es:
                    i = re.sub(r"v\d+$", "", e.findtext("a:id", "", ns).split("/abs/")[-1])
                    yield dict(id=i, title=clean(e.findtext("a:title", "", ns)), date=e.findtext("a:published", "", ns)[:10], venue="arXiv",
                               url="https://arxiv.org/abs/" + i, oa=True, kr=False, abstract=clean(e.findtext("a:summary", "", ns)))
                start += len(es)


def openalex(today):
    head = {"Authorization": "Bearer " + os.environ["OPENALEX_API_KEY"]}
    base = f"type:article|preprint,publication_date_precision:day|month,from_publication_date:{START}-01-01,to_publication_date:{today},"
    for f in ("primary_location.source.issn:" + JOURNALS, "primary_location.source.issn:" + KOREAN,
              "primary_topic.subfield.id:2003,institutions.country_code:KR"):
        cur = "*"
        while cur:
            j = get("openalex", OPENALEX, {"filter": base + f, "per_page": 100, "cursor": cur,
                    "select": "id,doi,title,abstract_inverted_index,publication_date,language,primary_location,open_access,cited_by_count,authorships"}, head).json()
            for w in j["results"]:
                src = (w.get("primary_location") or {}).get("source") or {}
                if not w.get("title"):
                    continue
                ix = w.get("abstract_inverted_index") or {}
                yield dict(id=w["id"].rsplit("/", 1)[-1], title=clean(w["title"]), date=w["publication_date"], venue=src.get("display_name") or "",
                           url=w.get("doi") or w["id"], oa=bool((w.get("open_access") or {}).get("is_oa")),
                           kr="country_code:KR" in f or f.endswith(KOREAN), ix=ix,
                           abstract=clean(" ".join(t for _, t in sorted((p, t) for t, ps in ix.items() for p in ps))))
            cur = j["meta"].get("next_cursor") if j["results"] else None


def main(today=None):
    today = today or dt.date.today()
    DATA.mkdir(exist_ok=True)
    papers, status = {}, {}
    for name, fn in (("arxiv", arxiv), ("openalex", openalex)):
        got = {}
        try:
            for p in fn(today):
                k = key(p["title"])
                if k in got:
                    got[k]["kr"] = got[k]["kr"] or p["kr"]
                else:
                    got[k] = p
            status[name] = f"정상 ({len(got):,}편)"
        except KeyError as e:
            status[name] = f"실패: {e} 없음"
        except Exception as e:                          # 한 소스가 막혀도 나머지는 저장
            status[name] = f"실패: {e}"
        for k, p in got.items():
            if k in papers:
                papers[k]["kr"] = papers[k]["kr"] or p["kr"]
            else:
                papers[k] = p
    print(json.dumps(status, ensure_ascii=False))
    if not papers:
        sys.exit("모든 소스 수집 실패")

    eq = {k: p for k, p in papers.items() if p["abstract"] and EQUITY.search(p["title"] + " " + p["abstract"]) and not CRYPTO.search(p["title"])}
    for p in eq.values():
        p["topics"] = [t for t, r in TOPICS.items() if r.search(p["title"] + " " + p["abstract"])]

    # 새 논문: 전에 본 적 없고 최근 120일 안에 나온 알파 관련 주식 논문
    f = DATA / "seen.txt"
    seen = set(f.read_text().split()) if f.exists() else set()
    since = str(today - dt.timedelta(days=120 if seen else 14))
    # 최근 14일 동안 찾은 것은 남겨 둔다. 읽는 쪽이 하루 쉬어도 빠지지 않는다
    old = DATA / "latest.json"
    prev = json.loads(old.read_text(encoding="utf-8")) if old.exists() else {"date": "", "papers": []}
    keep = [{**p, "found": p.get("found", prev["date"])} for p in prev["papers"]]
    keep = [p for p in keep if p["found"] >= str(today - dt.timedelta(days=14))]
    new = []
    for k, p in eq.items():
        text = p["title"] + " " + p["abstract"]
        if k in seen or p["date"] < since or not ALPHA.search(text):
            continue
        out = {a: p[a] for a in ("id", "title", "date", "venue", "url", "oa", "kr", "topics")}
        out.update(found=str(today), cost=bool(COST.search(text)), oos=bool(OOS.search(text)))
        # 저널 초록은 OpenAlex가 배포하는 색인 형태 그대로 둔다
        out.update({"abstract_index": p["ix"]} if "ix" in p else {"abstract": p["abstract"]})
        new.append(out)
    new.sort(key=lambda p: (p["cost"] + p["oos"], p["date"]), reverse=True)

    # 주제 추세: 기준 연도와 최근 12개월 비교. 두 소스가 모두 정상일 때만 갱신
    if all(s.startswith("정상") for s in status.values()):
        cut = str(today - dt.timedelta(days=365))
        A = [p for p in eq.values() if p["date"].startswith(str(START))]
        B = [p for p in eq.values() if cut < p["date"] <= str(today)]
        ca, cb = Counter(t for p in A for t in p["topics"]), Counter(t for p in B for t in p["topics"])
        rows = [dict(topic=t, base=round(ca[t] / len(A) * 100, 1), now=round(cb[t] / len(B) * 100, 1), n=cb[t]) for t in TOPICS if ca[t] + cb[t] >= 20] if A and B else []
        rows.sort(key=lambda r: r["base"] - r["now"])
        al = [p for p in B if ALPHA.search(p["title"] + " " + p["abstract"])]
        trend = dict(date=str(today), base_year=START, base_n=len(A), now_n=len(B), alpha_n=len(al),
                     alpha_cost=sum(bool(COST.search(p["title"] + " " + p["abstract"])) for p in al), topics=rows)
        (DATA / "trend.json").write_text(json.dumps(trend, ensure_ascii=False, indent=1), encoding="utf-8")

    body = dict(date=str(today), status=status, count=len(new), papers=new + keep)
    old.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
    f.write_text("\n".join(sorted(seen | set(eq))) + "\n")
    print(f"주식 논문 {len(eq):,}편, 새 논문 {len(new)}편")


if __name__ == "__main__":
    main()
