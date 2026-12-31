# quant-papers

한국·미국 주식 논문을 매일 모아 새로 나온 알파 관련 논문과 주제 추세를 저장합니다.

- **실행:** 매일 새벽(서울 시간) GitHub Actions. 직접 돌리려면 Actions → Daily papers → Run workflow
- **소스:** arXiv q-fin, OpenAlex(주요 재무 저널, 한국 기관 저자 논문, 재무연구, 선물연구)
- **필요한 비밀값:** `OPENALEX_API_KEY`

| 파일 | 내용 |
|---|---|
| `data/latest.json` | 최근 14일 동안 새로 찾은 논문(`found`는 찾은 날짜)과 소스별 수집 상태 |
| `data/trend.json` | 2024년 대비 최근 12개월 주제 비중 |
| `data/seen.txt` | 이미 본 논문 목록(제목 해시) |

Thank you to arXiv for use of its open access interoperability.
