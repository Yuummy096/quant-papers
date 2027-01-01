# quant-papers

홈페이지: https://yuummy096.github.io/quant-papers/

LP·유동성, 기업·주식, 퀀트, ETF·파생 등 금융 논문의 원문 제목, 초록, PDF 링크를 매일 모아 둘러보는 페이지입니다.

- **실행:** 매일 새벽(서울 시간) GitHub Actions. 직접 돌리려면 Actions → Daily papers → Run workflow
- **소스:** arXiv q-fin, OpenAlex(재무·회계 저널 30여 종, 한국 기관 저자 논문, NBER, 최근 SSRN)
- **필요한 비밀값:** `OPENALEX_API_KEY`
- **초록:** arXiv(메타데이터 CC0)와 크리에이티브 커먼즈로 공개된 논문만 원문 그대로 싣습니다.
- **Key Summary:** `docs/sum/`에 논문별로 둡니다. 쓰는 법과 규칙은 [SUMMARY.md](SUMMARY.md)
- 분야를 바꾸려면 `collect.py`의 `CATS`, 저널을 더하려면 `J1`, `J2`를 고칩니다.
- 논문에 적은 메모는 `메모` 탭에 모입니다.
- 저장한 논문, 메모, 내 알파는 방문자의 브라우저에만 저장됩니다.

Thank you to arXiv for use of its open access interoperability.
