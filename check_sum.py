"""docs/sum/*.json 요약을 검사하고 docs/sum/index.json({논문 id: [한 줄 결론, 작성일]})을 만든다.
요약을 추가하거나 고친 뒤 반드시 실행한다. 문제가 있으면 목록을 내보내고 1로 끝난다."""
import glob, json, pathlib, re, sys

S = pathlib.Path(__file__).parent / "docs"
known = {r[0]: r for f in glob.glob(str(S / "idx-*.json")) for r in json.load(open(f))}
err, idx = [], {}

if "--todo" in sys.argv:
    import datetime
    lim = (datetime.date.today() - datetime.timedelta(90)).isoformat()
    for c, n in zip("LCQDFAMX", "LP·유동성 기업·주식 퀀트·팩터 ETF·파생 수급·투자자 AI·데이터 금리·환율·거시 가상자산".split()):
        L = [r for r in known.values() if r[3] == "arXiv" and c in r[4] and r[2] > lim and not (S / "sum" / f"{r[0]}.json").exists()]
        print(f"\n[{n}] {len(L)}편")
        for r in sorted(L, key=lambda r: r[2], reverse=True)[:25]:
            print(r[0], r[2], r[4], r[1])
    sys.exit()


def txt(p, k, v, lo, hi):
    if not isinstance(v, str) or not lo <= len(v) <= hi:
        err.append(f"{p}: {k} 길이는 {lo}~{hi}자여야 함 ({len(v) if isinstance(v, str) else type(v).__name__})")
    elif re.search(r"[<>]|https?://|\\[a-z]+|\*\*", v):
        err.append(f"{p}: {k}에 태그, 주소, LaTeX, 마크다운을 넣지 않음")


def lst(p, k, v, lo, hi, a, b):
    if not isinstance(v, list) or not lo <= len(v) <= hi:
        return err.append(f"{p}: {k}는 {lo}~{hi}개여야 함")
    for x in v:
        txt(p, k, x, a, b)


for f in sorted((S / "sum").glob("*.json")):
    if f.name == "index.json":
        continue
    p, n0 = f.stem, len(err)
    try:
        j = json.loads(f.read_text())
    except ValueError as e:
        err.append(f"{p}: JSON 오류 {e}")
        continue
    if set(j) != set("id at one q flow core data charts find limit idea".split()):
        err.append(f"{p}: 항목 이름이 다름 {sorted(j)}")
        continue
    if j["id"] != p:
        err.append(f"{p}: id가 파일 이름과 다름")
    if p not in known:
        err.append(f"{p}: 논문 목록에 없음")
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", str(j["at"])):
        err.append(f"{p}: at은 YYYY-MM-DD")
    txt(p, "one", j["one"], 20, 110)
    txt(p, "q", j["q"], 60, 420)
    txt(p, "data", j["data"], 15, 260)
    lst(p, "core", j["core"], 1, 3, 30, 380)
    lst(p, "find", j["find"], 2, 6, 15, 220)
    lst(p, "limit", j["limit"], 1, 4, 8, 180)
    lst(p, "idea", j["idea"], 1, 3, 20, 220)
    if not 3 <= len(j["flow"]) <= 5:
        err.append(f"{p}: flow는 3~5단계")
    for x in j["flow"]:
        if len(x) != 2:
            err.append(f"{p}: flow 칸은 [제목, 설명]")
            continue
        txt(p, "flow 제목", x[0], 2, 26)
        txt(p, "flow 설명", x[1], 5, 60)
    if len(j["charts"]) > 2:
        err.append(f"{p}: charts는 2개까지")
    for c in j["charts"]:
        if set(c) != {"t", "u", "r", "n"} or not 2 <= len(c["r"]) <= 12:
            err.append(f"{p}: chart는 t, u, r(2~12줄), n")
            continue
        txt(p, "chart 제목", c["t"], 4, 50)
        txt(p, "chart 주석", c["n"], 2, 90)
        for r in c["r"]:
            if len(r) not in (2, 3) or not isinstance(r[0], str) or isinstance(r[1], bool) or not isinstance(r[1], (int, float)):
                err.append(f"{p}: chart 줄은 [이름, 숫자, 강조(선택)]")
    if len(err) == n0:
        idx[p] = [j["one"], j["at"]]

(S / "sum" / "index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")))
print(f"요약 {len(idx)}편")
print("\n".join(err))
sys.exit(bool(err))
