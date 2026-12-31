"""금융 논문의 원문 정보를 모아 docs/ 에 저장한다. 매일 GitHub Actions가 실행.

docs/idx-연도.json  논문 목록   docs/abs/연-월.json  원문 초록   docs/meta.json  수집 상태
초록은 arXiv(메타데이터 CC0)와 크리에이티브 커먼즈로 공개된 논문만 싣고, 나머지는 원문 링크만 둔다.
"""
import calendar, collections, datetime as dt, hashlib, html, json, os, pathlib, re, sys, time
import xml.etree.ElementTree as ET
import requests

START = 2024
ARXIV, OPENALEX = "https://export.arxiv.org/api/query", "https://api.openalex.org/works"
DOCS = pathlib.Path(__file__).parent / "docs"
WAIT, RETRY = {"arxiv": 3.5, "openalex": 0.12}, 10
FIELDS = "id t d v c u p n k a w l".split()   # 아이디 제목 날짜 출처 분야 링크 PDF 인용 한국 저자 추가일 초록라이선스

QFIN = " OR ".join("cat:q-fin." + c for c in "CP GN MF PM PR RM ST TR".split())
FIN = "primary_topic.subfield.id:2003,"
# 재무·계량 저널 / 기업재무·회계 저널
J1 = "0022-1082|0304-405X|0893-9454|0022-1090|1572-3097|1469-7688|0095-4918|1386-4181|0378-4266|0927-5398|0960-1627|0949-2984|0270-7314|1074-1240|0015-198X|1479-8409|2640-3943|1460-1559|1350-486X|1945-497X"
J2 = "0929-1199|0165-4101|0021-8456|0001-4826|2046-9128|1042-9573|0046-3892|0927-538X|2045-9920|2164-5744|1380-6653|1572-3089|0165-1889|1354-7798"
KR = "1229-0351|2713-6531|1229-988X|2713-6647|2005-8187"
QUERIES = [("", "primary_location.source.issn:" + J1), ("", "primary_location.source.issn:" + J2), ("", FIN + "primary_location.source.issn:0025-1909"),
           ("kr", "primary_location.source.issn:" + KR), ("kr", FIN + "institutions.country_code:KR"),
           ("", FIN + "primary_location.source.id:S2809516038"), ("ssrn", FIN + "primary_location.source.issn:1556-5068")]
SSRN_DAYS = 240                                # SSRN은 양이 많아 최근 것만. 연도만 등록된 것(1월 1일)은 제목이 L·Q·D·F에 맞을 때만

rx = lambda s: re.compile(s, re.I)
CATS = {
 "L": rx(r"liquidity|illiquid|market[- ]mak|bid[- ]ask|limit order|order (book|flow)|price impact|market impact|optimal execution|authorized participant|dealer|microstructure|trading cost|transaction cost|automated market|유동성|호가|시장\s?조성|스프레드|미시\s?구조"),
 "C": rx(r"earnings|dividend|buyback|repurchas|payout|merger|acquisition|takeover|\bipos?\b|initial public|governance|board|\bceos?\b|executive|insider|activis|valuation|analyst|corporate|firms?\b|capital structure|disclosure|innovation|shareholder|spin-?off|private equity|venture|기업|배당|자사주|공시|지배구조|경영|주주|상장"),
 "Q": rx(r"anomal|cross-section|return predict|predict\w* (stock |equity )?return|long[- ]short|sharpe|\balpha\b|abnormal return|momentum|reversal|mispric|factor (model|invest|premi|return|zoo|timing)|asset pric|trading (strateg|signal|rule)|risk premi|portfolio|backtest|stock return|초과수익|모멘텀|이상\s?현상|팩터|포트폴리오"),
 "D": rx(r"\betfs?\b|exchange[- ]traded|options?\b|futures|derivativ|volatility|hedg|index (inclusion|rebalanc|fund|addition)|passive|leveraged|swaps?\b|\bvix\b|autocall|structured product|옵션|선물|파생|변동성|헤지|상장지수"),
 "F": rx(r"retail|institutional (investor|owner|trad)|short[- ]sell|short interest|foreign (investor|owner)|fund flow|mutual fund|hedge fund|sentiment|attention|herding|individual investor|household|crowding|disposition effect|behavio|개인\s?투자자|외국인|기관\s?투자자|공매도|투자\s?심리"),
 "A": rx(r"machine learning|deep learning|neural|\bllms?\b|language model|artificial intelligence|\bai\b|transformer|reinforcement learning|textual|natural language|alternative data|big data|머신러닝|딥러닝|인공지능|텍스트"),
 "M": rx(r"monetary|interest rate|\bbonds?\b|yield curve|term structure|treasur|exchange rate|currenc|inflation|credit (risk|spread|market)|central bank|macroeconom|banks?\b|금리|환율|채권|통화\s?정책|은행|인플레이션"),
 "X": rx(r"crypto(?!graph)|bitcoin|ethereum|\bdefi\b|decentrali[sz]ed|stablecoin|token|blockchain|가상자산|암호화폐|비트코인|스테이블"),
}

S = requests.Session()
S.headers["User-Agent"] = "quant-papers/2.0 (+https://github.com/yuummy096/quant-papers)"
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


clean = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(html.unescape(s or "")))).strip()
key = lambda t: re.sub(r"[\W_]+", "", t.lower())
http = lambda u: u if (u or "").startswith("https://") else ("https://" + u[7:] if (u or "").startswith("http://") else "")


def cats(title, abstract):
    """제목에 나오거나 초록에 두 번 이상 나오면 그 분야로 본다."""
    return "".join(c for c, r in CATS.items() if r.search(title) or len(list(r.finditer(abstract))) >= 2)


def names(a):
    return ", ".join(a[:3]) + (f" 외 {len(a) - 3}명" if len(a) > 3 else "")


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
                    t, ab = clean(e.findtext("a:title", "", ns)), clean(e.findtext("a:summary", "", ns))
                    yield dict(id=i, t=t, d=e.findtext("a:published", "", ns)[:10], v="arXiv", c=cats(t, ab), u="https://arxiv.org/abs/" + i,
                               p="https://arxiv.org/pdf/" + i, n=0, k=0, a=names([clean(x.text) for x in e.findall("a:author/a:name", ns)]), l="arXiv", ab=ab)
                start += len(es)


def openalex(today):
    head = {"Authorization": "Bearer " + os.environ["OPENALEX_API_KEY"]}
    for kind, f in QUERIES:
        since = dt.date((today - dt.timedelta(days=SSRN_DAYS)).year, 1, 1) if kind == "ssrn" else dt.date(START, 1, 1)
        precision = "" if kind == "ssrn" else "publication_date_precision:day|month,"
        flt = f"type:article|preprint|report|review,{precision}from_publication_date:{since},to_publication_date:{today}," + f
        cur = "*"
        while cur:
            j = get("openalex", OPENALEX, {"filter": flt, "per_page": 100, "cursor": cur,
                    "select": "id,doi,title,abstract_inverted_index,publication_date,primary_location,best_oa_location,cited_by_count,authorships"}, head).json()
            for w in j["results"]:
                t = clean(w.get("title"))
                if len(t) < 12 or re.match(r"(correction|erratum|corrigendum|retract|editorial|issue information|front matter|index to|call for papers|announcement)", t, re.I):
                    continue
                ab = clean(" ".join(x for _, x in sorted((p, x) for x, ps in (w.get("abstract_inverted_index") or {}).items() for p in ps)))
                c = cats(t, ab)
                if not c or (kind == "ssrn" and w["publication_date"].endswith("-01-01") and not set("LQDF") & set(cats(t, ""))):
                    continue
                pl, oa = w.get("primary_location") or {}, w.get("best_oa_location") or {}
                lic = oa.get("license") or pl.get("license") or ""
                show = ab if len(ab) > 80 and re.match(r"cc-|cc0|public-domain", lic) else ""
                v = (pl.get("source") or {}).get("display_name") or ""
                v = {"SSRN Electronic Journal": "SSRN", "National Bureau of Economic Research": "NBER", "arXiv (Cornell University)": "arXiv"}.get(v, v)
                yield dict(id=w["id"].rsplit("/", 1)[-1], t=t, d=w["publication_date"], v=v, c=c, u=http(w.get("doi")) or w["id"], p=http(oa.get("pdf_url")),
                           n=w.get("cited_by_count") or 0, k=int(kind == "kr"), a=names([clean((a.get("author") or {}).get("display_name")) for a in w.get("authorships") or []]),
                           l=lic if show else "", ab=show)
            cur = j["meta"].get("next_cursor") if j["results"] else None


def merge(a, b):
    """같은 제목의 논문을 합친다. 저널 정보는 저널 쪽, 초록과 PDF는 있는 쪽을 쓴다."""
    pre = ("arXiv", "SSRN", "NBER")
    main, other = (b, a) if a["v"] in pre and b["v"] not in pre else (a, b)
    out = dict(main, k=a["k"] | b["k"], n=max(a["n"], b["n"]), c="".join(x for x in CATS if x in a["c"] + b["c"]))
    for f in ("p", "ab", "a"):
        if not out[f]:
            out[f] = other[f]
            if f == "ab":
                out["l"] = other["l"]
    return out


def main(today=None):
    today = today or dt.date.today()
    (DOCS / "abs").mkdir(parents=True, exist_ok=True)
    old, status, got = {}, {}, {}
    for f in DOCS.glob("idx-*.json"):
        for r in json.loads(f.read_text(encoding="utf-8")):
            r = dict(zip(FIELDS, r)); old[key(r["t"])] = r
    absx = {}
    for f in (DOCS / "abs").glob("*.json"):
        absx.update(json.loads(f.read_text(encoding="utf-8")))

    for name, fn in (("arxiv", arxiv), ("openalex", openalex)):
        part = []
        try:
            for p in fn(today):
                part.append(p)
            status[name] = f"정상 ({len(part):,}편)"
        except KeyError as e:
            status[name] = f"실패: {e} 없음"
        except Exception as e:                          # 막혀도 받은 데까지는 쓰고, 나머지는 어제 것을 유지
            status[name] = f"실패: {e}"
        for p in part:
            if p["c"]:
                k = key(p["t"])
                got[k] = merge(got[k], p) if k in got else p
    print(json.dumps(status, ensure_ascii=False))
    if not got:
        sys.exit("모든 소스 수집 실패")

    rows, new, weekly = {}, 0, today.weekday() == 6
    for k, p in got.items():
        o = old.get(k)
        late = p["d"] < str(today - dt.timedelta(days=90)) and not (p["v"] == "SSRN" and p["d"].endswith("-01-01"))    # 오래된 논문이 뒤늦게 잡힌 것은 새 논문으로 치지 않는다
        p["w"] = o["w"] if o else (str(today) if old and not late else "")
        new += bool(p["w"]) and not o
        if o and not weekly:
            p["n"] = o["n"]                             # 인용수는 일요일에만 갱신해 매일의 변경량을 줄인다
        if o and not p["ab"] and o["l"]:
            p["ab"], p["l"] = absx.get(o["id"], ""), o["l"]
        rows[k] = p
    for k, o in old.items():
        if k not in rows:
            rows[k] = dict(o, ab=absx.get(o["id"], ""))
    P = sorted(rows.values(), key=lambda p: (p["d"], p["id"]), reverse=True)

    dump = lambda f, x, o="[]": f.write_text(o[0] + "\n" + ",\n".join(x) + "\n" + o[1] + "\n", encoding="utf-8")
    J = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    years, months = collections.defaultdict(list), collections.defaultdict(list)
    for p in P:
        years[p["d"][:4]].append(J([p[f] for f in FIELDS]))
        if p["ab"]:
            months[p["d"][:7]].append(J(p["id"]) + ":" + J(p["ab"]))
    for y, x in years.items():
        dump(DOCS / f"idx-{y}.json", x)
    for m, x in months.items():
        dump(DOCS / "abs" / f"{m}.json", x, "{}")
    meta = dict(date=str(today), status=status, total=len(P), new=new, years={y: len(years[y]) for y in sorted(years, reverse=True)})
    (DOCS / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"전체 {len(P):,}편, 새 논문 {new}편, 초록 공개 {sum(bool(p['ab']) for p in P):,}편")
    print(collections.Counter(c for p in P for c in p["c"]).most_common(), collections.Counter(p["v"] for p in P).most_common(25))


if __name__ == "__main__":
    main()
