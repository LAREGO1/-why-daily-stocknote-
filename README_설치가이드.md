# WHY DAILY 증시노트 — 5분 무료 설치 가이드

코딩을 몰라도 **무료**로 대시보드 웹 주소를 만들고, 평일 아침·장 마감마다 자동으로 시세가 갱신되게 연결하는 순서입니다.

---

## 1단계. GitHub 저장소 만들기 및 파일 업로드

1. [GitHub](https://github.com)에 로그인(또는 무료 가입)합니다.
2. 오른쪽 위 **`+`** → **`New repository`**를 누릅니다.
3. 저장소 이름(예: `why-daily-stocknote`)을 입력하고 **`Public`**(공개)을 선택한 뒤 **`Create repository`**를 누릅니다.
4. 내려받은 `whydaily_stocknote_deploy_kit.zip`의 **압축을 풉니다.**
5. 새 저장소 화면에서 **`uploading an existing file`**을 눌러 압축을 푼 폴더 **안의 파일과 폴더를 그대로** 끌어다 놓습니다.
   - 주의: **`.github/workflows/update-market.yml`**은 앞이 점(`.`)으로 시작하는 **숨김 폴더**입니다.
   - Windows: 파일 탐색기 → **보기 → 표시 → 숨긴 항목** 체크
   - Mac: Finder에서 **`Cmd + Shift + .`** 누르기
   - `.github` 폴더까지 빠짐없이 올라갔는지 확인한 뒤 아래쪽 **`Commit changes`**를 누릅니다.

---

## 2단계. 자동 갱신 권한 켜기 & 수동 실행 테스트

1. GitHub 저장소 상단 **`Settings`** → 왼쪽 메뉴 **`Actions`** → **`General`**로 이동합니다.
2. 화면을 아래로 내려 **`Workflow permissions`**에서 **`Read and write permissions`**를 선택하고 **`Save`**를 누릅니다.
3. 저장소 상단 **`Actions`** 탭 → 왼쪽 **`Update WHY DAILY Market Data`**를 누릅니다.
4. 오른쪽 **`Run workflow`** → 녹색 **`Run workflow`** 버튼을 눌러 1회 수동 실행합니다.
5. 약 1분 뒤 초록색 체크 표시(✅)가 뜨고, 저장소의 `data.json` 수정 시간이 방금으로 바뀌면 자동 갱신 준비가 끝난 것입니다.
   - 이후부터는 평일 **07:10 KST**(미국 마감 후)와 **16:15 KST**(한국 마감 후)에 자동으로 업데이트됩니다.

---

## 3단계. 무료 웹 주소 만들기 (Cloudflare Pages 또는 Vercel)

### 방법 A. Cloudflare Pages (추천)
1. [Cloudflare](https://dash.cloudflare.com) 로그인 → **`Workers & Pages`** → **`Create`** → **`Pages`** → **`Connect to Git`**을 누릅니다.
2. 방금 만든 GitHub 저장소(`why-daily-stocknote`)를 선택합니다.
3. 빌드 설정은 아무것도 건드리지 말고 **`Save and Deploy`**를 누릅니다.
4. 잠시 후 **`https://why-daily-stocknote.pages.dev`** 같은 무료 웹 주소가 생성됩니다.

### 방법 B. Vercel
1. [Vercel](https://vercel.com) 로그인 → **`Add New…`** → **`Project`**에서 GitHub 저장소를 선택합니다.
2. 설정을 그대로 두고 **`Deploy`**를 누르면 **`https://why-daily-stocknote.vercel.app`** 형태의 주소가 생성됩니다.

---

## 4단계. 네이버 블로그에 연결하기

생성된 대시보드 웹 주소(`*.pages.dev` 또는 `*.vercel.app`)를 아래 위치에 넣어 이웃들이 편하게 열어보게 하세요.

- **블로그 상단 메뉴**: 블로그 관리 → 메뉴·글 관리 → 상단 메뉴에 외부 링크로 추가 (예: `증시노트`)
- **사이드바 위젯**: 배너 이미지나 텍스트 링크로 연결
- **시황 포스팅 하단**: “오늘 수치는 [WHY DAILY 증시노트]에서 한눈에 확인하세요” 링크 삽입
- 대시보드 하단의 **블로그 연결 주소**는 현재 `https://blog.naver.com/archimall`로 설정되어 있으며, `data.json`의 `config.naverBlogUrl`에서 언제든 바꿀 수 있습니다.

---

## 5단계. (선택) 한국 10년물 국채금리 자동 연동 — 한국은행 ECOS 무료 키

기본 상태에서도 미국 지수·금리·환율·비트코인·유가·금·VIX·국내외 주요 종목은 API 키 없이 자동 갱신됩니다.
**한국 10년물 국채금리**까지 자동으로 바꾸고 싶을 때만 아래를 추가하세요.

1. [한국은행 경제통계시스템(ECOS) Open API](https://ecos.bok.or.kr/api/)에서 무료 인증키를 발급받습니다.
2. GitHub 저장소 → **`Settings`** → **`Secrets and variables`** → **`Actions`** → **`New repository secret`**을 누릅니다.
3. **Name**에 `ECOS_API_KEY`, **Secret**에 발급받은 키를 붙여 넣고 **`Add secret`**을 누릅니다.
4. 다음 자동/수동 실행부터 한국 10년물 국채금리도 함께 갱신됩니다.

---

### 참고: 수동 관리가 필요한 항목
- **코스피 야간선물**, **코리아 밸류업**, **스페이스X(`SPCX`, 비상장)**, **국내 수급**, **공모주 일정**은 무료 시세 API에서 제공되지 않을 수 있어, 오류 시 기존 `data.json` 값을 지우지 않고 안전하게 유지하도록 설계했습니다.
- 필요할 때 GitHub에서 `data.json` 파일을 직접 열어 숫자나 문구만 수정하고 저장하면 웹 화면에 바로 반영됩니다.
