# PandasAI 데모와 수업 활동

표에 말로 질문하면 AI가 파이썬 코드를 써서 답해 주는 PandasAI를 Colab에서 써 보는 노트북과, 그 답이 맞는지 직접 계산해 확인하는 수업 활동이에요.

| 노트북 | 무엇을 하나요 | 누구에게 맞나요 | API 키 |
|---|---|---|---|
| **AI의 답 확인하기** (`check_ai_answers.ipynb`)<br>[![Colab에서 열기](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/tigerjk9/PandasAI/blob/master/check_ai_answers.ipynb) | 2023년에 AI가 한 답을 직접 계산해 확인해요 | 수업에서 쓸 선생님과 학생. 활동 1~3은 순위와 막대그래프, 4~5는 평균과 상관관계를 다뤄요 | 필요 없음 |
| **PandasAI 데모** (`PandasAI_demo.ipynb`)<br>[![Colab에서 열기](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/tigerjk9/PandasAI/blob/master/PandasAI_demo.ipynb) | AI에게 직접 질문하고, AI가 쓴 코드까지 봐요 | API 키가 있는 선생님, 파이썬을 조금 아는 분 | 필요함(유료) |

## 데모 실행하기

1. **키 받기** [platform.openai.com](https://platform.openai.com/api-keys)에서 API 키를 만들어요.
2. **보안 비밀 등록** Colab 왼쪽 🔑(보안 비밀)에 `OPENAI_API_KEY`라는 이름으로 키를 넣고 '노트북 액세스'를 켜요.
3. **실행** 위에서부터 셀을 차례로 실행해요. 6번 연결 점검에서 문제가 있으면 무엇을 고칠지 알려 줘요.

설치한 뒤 Colab이 세션을 다시 시작하라고 하면 다시 시작하고, 설치 셀은 건너뛰고 다음 셀부터 실행해 주세요.

## 비용과 안전

- 질문 하나마다 요금이 나가요. AI가 쓴 코드에서 오류가 나면 다시 물어서 호출이 4번까지 늘 수 있어요. `gpt-6-luna`의 값은 100만 토큰에 입력 0.10달러, 출력 0.50달러로 안내돼 있어요(2026년 12월 23일에 찾아본 값). 쓰기 전에 OpenAI 가격표를 확인하고 사용 한도를 정해 두세요.
- 표의 열 이름과 처음 다섯 줄이 OpenAI로 전송돼요. 학생 이름, 성적, 연락처 같은 개인정보가 든 표는 넣지 마세요.
- AI가 쓴 코드가 세션 안에서 바로 실행돼요. 내 PC가 아니라 Colab에서만 실행하고, Google 드라이브는 연결하지 마세요.
- 키를 노트북이나 GitHub에 적지 마세요.

## 버전과 모델

- `pandasai==0.4.0`, `openai==0.27.10`으로 고정했어요. 이 데모가 쓰는 `PandasAI` 클래스는 pandasai 2.3.2와 3.0.0에 없어요. 게다가 3.0.0은 파이썬 3.12 미만만 지원하고, 2.3.2는 `pandas==1.5.3`을 요구해서 Colab의 파이썬 3.13에서는 설치에 실패해요. 0.4.0에는 알려진 보안 취약점이 있어서 학습용으로만 써 주세요.
- 전에 쓰던 `gpt-4o-mini`는 2027년 1월 14일에 종료될 예정이라 `gpt-6-luna`로 바꿨어요. 모델이 또 바뀌면 데모 5번 셀의 `MODEL` 값만 고치면 돼요.

## 알아 둘 점

- `gpt-6-luna`는 OpenAI 안내를 보고 골랐고, 실제 키로 불러 보지는 못했어요. 점검은 가짜 서버로만 했어요.
- 데모에 저장된 답과 그래프는 2023년 실행 예시예요. 지금 실행하면 다를 수 있어요.
- 나라 데이터는 출처가 적혀 있지 않은 연습용 숫자예요. 이상해 보이는 값도 있는데, 그것을 찾는 일이 수업 활동 2예요.

## 노트북 점검하기 (고치는 분께)

파이썬 3.12나 3.13에서 `pip install pandasai==0.4.0 openai==0.27.10 "pandas>=2.0.1,<3" seaborn nbclient ipykernel`로 설치한 뒤 `python tests/check_notebooks.py`를 실행해요. 가짜 서버만 써서 요금이 나가지 않아요.
