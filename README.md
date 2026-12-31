# quant-papers

한국·미국 주식 논문을 매주 모아 새로 나온 알파 관련 논문과 주제 추세를 저장합니다.

- **실행:** 매주 토요일 새벽(서울 시간) GitHub Actions. 직접 돌리려면 Actions → Weekly papers → Run workflow
- **소스:** arXiv q-fin, OpenAlex(주요 재무 저널, 한국 기관 저자 논문, 재무연구, 선물연구)
- **필요한 비밀값:** `OPENALEX_API_KEY`

| 파일 | 내용 |
|---|---|
| `data/latest.json` | 이번 실행에서 새로 찾은 논문과 소스별 수집 상태 |
| `data/trend.json` | 2024년 대비 최근 12개월 주제 비중 |
| `data/seen.txt` | 이미 본 논문 목록(제목 해시) |

Thank you to arXiv for use of its open access interoperability.
