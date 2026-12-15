# HR·노무 데일리 뉴스 리뷰 (GitHub Pages 자동화 패키지)

매일 오전 7시(KST) 기준으로 **전일 오전 7시 ~ 당일 오전 7시(24시간)** 동안 발행된 주요 HR·노무 기사 10건을 자동 수집하여 `articles.json`을 갱신하고 GitHub Pages에 반영합니다.

## 설정 방법
1. GitHub에 새 저장소를 만들고 이 폴더의 모든 파일(`.github/workflows/daily-update.yml` 포함)을 업로드합니다.
2. **Settings → Pages → Branch: `main` / `/ (root)`**를 선택해 저장합니다.
3. **Settings → Actions → General → Workflow permissions**에서 **Read and write permissions**를 선택해 저장합니다.
4. **Actions** 탭에서 `Daily HR & Labor News Update (07:00 KST)`를 선택해 `Run workflow`로 즉시 테스트할 수 있습니다.
