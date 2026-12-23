"""두 노트북을 가짜 OpenAI 서버로 끝까지 실행해 점검해요. 진짜 API는 부르지 않아요.

실행: python tests/check_notebooks.py
"""
import ast
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import nbformat
import seaborn as sns
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError

ROOT = Path(__file__).resolve().parent.parent
MODEL = "gpt-6-luna"
ERRORS = {
    "bad_key": (401, "invalid_api_key", "Incorrect API key provided: sk-test."),
    "no_model": (404, "model_not_found", f"The model `{MODEL}` does not exist or you do not have access to it."),
    "bad_param": (400, "unsupported_parameter", "Unsupported parameter: 'max_tokens' is not supported with this model."),
    "quota": (429, "insufficient_quota", "You exceeded your current quota, please check your plan and billing details."),
    "inactive": (429, "billing_not_active", "Your account is not active, please check your billing details on our website."),
    "hard_limit": (400, "billing_hard_limit_reached", "Billing hard limit has been reached"),
    "no_credit": (429, "credit_balance_exhausted", "You have no credits remaining. Add credits to continue using the API"
                  " at https://platform.openai.com/settings/organization/billing/."),
    "spend_limit": (429, "project_spend_limit_exceeded", "This project has reached its limit."),
    "unknown_429": (429, "something_new", "Please slow down."),
    "per_day": (429, "rate_limit_exceeded", f"Rate limit reached for {MODEL} on requests per day (RPD): Limit 200. Please try again in 7m12s."),
    "rate": (429, "rate_limit_exceeded", f"Rate limit reached for {MODEL} on requests per min (RPM): Limit 3."
             " You can increase your rate limit by adding a payment method at https://platform.openai.com/account/billing."),
    "server_500": (500, "server_error", "The server had an error while processing your request."),
    "server_503": (503, "server_error", "Try again."),
}
CODES = {  # 가짜 AI가 답으로 보내는 코드
    "numpy": "import numpy as np\nprint(np.sum(df['gdp'] > 0))",
    "numpy_retry": "import numpy as np\nprint(np.sum(df['gdp'] > 0))",
    "long": "print('x' * 5000)",
    "bad_import": "import requests\nprint(1)",
}
# 새 커널에서 이 셀들만 순서대로 실행했을 때, 마지막 셀에 나와야 하는 안내
SKIPPED = [
    ("6번만 실행", ["forgeCheck001"], "아직 실행하지 않은 셀"),
    ("나라 데이터 없이 6번", ["ohPMkz4zDqxz", "MhByl8oxEJFH", "forgeSetup001", "forgeCheck001"], "아직 실행하지 않은 셀"),
    ("라이브러리 없이 키 셀", ["MhByl8oxEJFH"], "라이브러리를 아직"),
    ("라이브러리 없이 모델 셀", ["forgeSetup001"], "라이브러리를 아직"),
    ("키 없이 모델 셀", ["ohPMkz4zDqxz", "forgeSetup001"], "API 키가 아직"),
    ("라이브러리 없이 팁 데이터", ["JjapYQzTgERg"], "라이브러리를 아직"),
    ("6번 없이 ask", ["ohPMkz4zDqxz", "nyRo07nqD08l", "MhByl8oxEJFH", "forgeSetup001", "forgeAsk00001"], "6번 연결 점검 셀"),
    ("모델 셀 없이 ask", ["ohPMkz4zDqxz", "nyRo07nqD08l", "forgeCheck001", "forgeAsk00001"], "아직 실행하지 않은 셀"),
    ("나라 데이터 없이 ask", ["ohPMkz4zDqxz", "MhByl8oxEJFH", "forgeSetup001", "forgeCheck001", "forgeAsk00001"], "3번 나라 데이터 셀"),
    ("ask 없이 팁 질문", ["forgeAsk00002"], "ask 셀을 먼저"),
    ("ask 없이 내 질문", ["jp7mIeTOiQ_y"], "ask 셀을 아직"),
]


class FakeOpenAI(BaseHTTPRequestHandler):
    mode = "ok"
    requests = []  # 받은 요청 본문
    stray = []     # 채팅 주소가 아닌 곳으로 가려던 요청(진짜 인터넷 포함)

    def log_message(self, *args):
        pass

    def do_CONNECT(self):  # 프록시로도 지정해 두어서, 밖으로 나가려는 https 요청이 여기에 걸려요.
        FakeOpenAI.stray.append(self.path)
        self.send_error(403)

    do_GET = do_CONNECT

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not self.path.endswith("/chat/completions"):
            FakeOpenAI.stray.append(self.path)
        FakeOpenAI.requests.append(body)
        text = body["messages"][0]["content"]
        extra = sorted(set(body) - {"model", "messages"})
        if self.mode in ERRORS:
            status, code, message = ERRORS[self.mode]
        elif extra:  # 요즘 모델처럼 2023년 설정값을 거절해요.
            status, code, message = 400, "unsupported_parameter", f"Unsupported parameter: '{extra[0]}' is not supported with this model."
        else:
            status = 200
        if status != 200:
            return self.reply(status, {"error": {"message": message, "type": "error", "code": code}})
        if self.mode == "prose":
            content = "I am sorry, I cannot help with that."
        elif self.mode == "always_fail" or (self.mode in ("fail_once", "numpy_retry") and "It fails with the following error" not in text):
            content = "<startCode>\nprint(df['no_such_column'])\n<endCode>"
        elif self.mode in CODES:
            content = f"<startCode>\n{CODES[self.mode]}\n<endCode>"
        elif "Plot" in text or "Visualize" in text:
            content = "<startCode>\nimport matplotlib.pyplot as plt\nplt.scatter(range(len(df)), df.iloc[:, 1])\nplt.show()\n<endCode>"
        else:
            content = "```python\nprint(len(df))\n```"
        self.reply(200, {"id": "x", "object": "chat.completion", "created": 1, "model": body["model"],
                         "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
                         "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})

    def reply(self, status, data):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


failures = []


def check(name, passed, detail=""):
    print(("통과  " if passed else "실패  ") + name + ("" if passed else f"\n      {str(detail)[:600]}"))
    if not passed:
        failures.append(name)


def output_text(cell):
    parts = []
    for out in cell.get("outputs", []):
        parts.append(out.get("text", "") or out.get("evalue", "") or str(out.get("data", {}).get("text/plain", "")))
    return "\n".join(parts)


class Runner:
    """노트북을 셀 단위로 실행해요. 설치 셀은 건너뛰어요."""

    def __init__(self, path, env):
        self.nb = nbformat.read(path, 4)
        self.nb.cells = [c for c in self.nb.cells if c.cell_type == "code" and "!pip" not in c.source]
        for cell in self.nb.cells:
            cell.outputs = []
        self.folder = tempfile.TemporaryDirectory()  # pandasai가 만드는 cache 파일이 저장소에 남지 않게 해요.
        self.client = NotebookClient(self.nb, timeout=60, kernel_name="python3", resources={"metadata": {"path": self.folder.name}})
        self.env = {**os.environ, **env}

    def __enter__(self):
        self.context = self.client.setup_kernel(env=self.env)
        self.context.__enter__()
        return self

    def __exit__(self, *exc):
        self.context.__exit__(*exc)
        self.folder.cleanup()

    def run(self, cell):
        """셀을 실행하고 출력 글자를 돌려줘요. 오류로 멈췄으면 앞에 '멈춤:'을 붙여요."""
        try:
            self.client.execute_cell(cell, 0)
        except CellExecutionError:
            return "멈춤: " + output_text(cell)
        return output_text(cell)

    def code(self, source):
        cell = nbformat.v4.new_code_cell(source)
        self.nb.cells.append(cell)
        return self.run(cell)


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOpenAI)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fake = f"http://127.0.0.1:{server.server_port}"
    env = {"OPENAI_API_BASE": f"{fake}/v1", "OPENAI_API_KEY": "sk-test-dummy", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
    env.update({name: fake for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")})
    sns.load_dataset("tips")  # 연습용 데이터는 여기서 한 번 받아 두고, 노트북은 받아 둔 파일을 써요.

    demo_path, check_path = ROOT / "PandasAI_demo.ipynb", ROOT / "check_ai_answers.ipynb"
    demo, activity = nbformat.read(demo_path, 4), nbformat.read(check_path, 4)
    for name, nb in (("데모", demo), ("활동", activity)):
        nbformat.validate(nb)
        check(f"{name}: 노트북 형식이 올바름", True)

    print("\n[데모 노트북: 정상]")
    with Runner(demo_path, env) as r:
        outputs = [r.run(cell) for cell in list(r.nb.cells)]
        joined = "\n".join(outputs)
        check("모든 셀이 멈추지 않고 실행됨", "멈춤:" not in joined and "Unfortunately" not in joined, joined)
        check("연결 점검 성공 안내", "연결 성공!" in joined, joined)
        check("질문 10개에 요청 10번", len(FakeOpenAI.requests) == 10, len(FakeOpenAI.requests))
        check("model과 messages만 보냄", all(set(b) == {"model", "messages"} and b["model"] == MODEL for b in FakeOpenAI.requests),
              [sorted(b) for b in FakeOpenAI.requests])
        check("ask가 질문, 코드, 답을 보여 줌", all(s in outputs[-3] for s in ("[질문]", "[AI가 쓴 코드]\nprint(len(df))", "[답]\n10")), outputs[-3])
        check("질문이 비어 있으면 부르지 않음", "질문이 비어 있어요" in outputs[-1], outputs[-1])
        check("df는 나라 표, tips_df는 팁 표", r.code("print(len(df), len(tips_df))").strip() == "10 244")

        print("\n[데모 노트북: 오류 안내]")
        expected = {"bad_key": "API 키가 올바르지 않거나", "no_model": f"모델 '{MODEL}'을(를) 쓸 수 없다고", "bad_param": "받지 않는 설정값",
                    "quota": "남은 크레딧", "inactive": "남은 크레딧", "hard_limit": "남은 크레딧", "no_credit": "남은 크레딧",
                    "spend_limit": "남은 크레딧", "unknown_429": "사용 한도에 걸린 것", "per_day": "하루에 쓸 수 있는", "rate": "요청이 너무 많았어요", "prose": "코드가 아닌 글로", "always_fail": "계속 오류가 났어요",
                    "server_500": "서버 쪽 문제", "server_503": "서버 쪽 문제", "bad_import": "허용되지 않은 라이브러리"}
        for mode, message in expected.items():
            FakeOpenAI.mode = mode
            before = len(FakeOpenAI.requests)
            text = r.code("check_connection()") + r.code("ask(df, 'How many countries?')")
            check(f"{mode}: 두 곳 모두 한국어 안내, 예전 코드는 보이지 않음", text.count(message) == 2 and "[AI가 쓴 코드]" not in text, text)
            if mode == "always_fail":
                check("계속 실패하면 질문 하나에 요청 4번", len(FakeOpenAI.requests) - before == 8, len(FakeOpenAI.requests) - before)
        FakeOpenAI.mode = "fail_once"
        text = r.code("ask(df, 'How many countries?')")
        check("첫 코드가 실패하면 고쳐 쓴 코드를 보여 줌",
              "1번 고쳐 썼어요" in text and "print(len(df))" in text and "no_such_column" not in text and "[답]\n10" in text, text)
        for mode, calls in (("numpy", 1), ("numpy_retry", 2)):
            FakeOpenAI.mode = mode
            before = len(FakeOpenAI.requests)
            text = r.code("ask(df, 'How many countries?')")
            check(f"{mode}: import numpy가 있는 코드도 요청 {calls}번에 답함", "[답]\n10" in text and len(FakeOpenAI.requests) - before == calls, text)
        FakeOpenAI.mode = "long"
        text = r.code("ask(df, 'How many countries?')")
        check("긴 답은 2,000자만 보여 줌", "x" * 2000 in text and "x" * 2001 not in text and "전체 5,000자" in text, text[-200:])
        text = r.code("OPENAI_API_KEY = 'sk-abcd\\nEFGH1234'\nprint(hide_key('Bearer sk-abcd\\nEFGH1234 / sk-other99'), hide_key(repr(OPENAI_API_KEY)))")
        check("오류 문구에서 키를 가림", "키 가림" in text and not any(w in text for w in ("abcd", "EFGH", "other99")), text)
        FakeOpenAI.mode = "ok"
        text = r.code("import openai\nopenai.api_base = 'http://127.0.0.1:9/v1'\ncheck_connection()")
        check("서버에 연결할 수 없을 때 안내", "연결하지 못했어요" in text, text)
        text = r.code("""llm = OpenAI(api_token='sk-test-dummy')
llm._supported_chat_models = [MODEL]
llm.model = MODEL
llm.codes = []
pandas_ai = PandasAI(llm, enable_cache=False)
openai.api_base = '%s/v1'
check_connection()""" % fake)
        check("원래 클래스는 거절당함(가짜 서버가 실제로 검사함)", "받지 않는 설정값" in text, text)

    print("\n[데모 노트북: 키나 데이터가 없을 때]")
    before = len(FakeOpenAI.requests)
    with tempfile.TemporaryDirectory() as empty, Runner(demo_path, {**env, "OPENAI_API_KEY": "", "SEABORN_DATA": empty}) as r:
        outputs = {cell.source: r.run(cell) for cell in list(r.nb.cells)}
        find = lambda word: next(text for source, text in outputs.items() if word in source)
        check("키가 없으면 키 셀에서 멈춤", find("userdata.get").startswith("멈춤:") and "키가 없어서" in find("userdata.get"), find("userdata.get"))
        check("모델 셀도 멈춤", "API 키가 아직 없어요" in find("class NewOpenAI"), find("class NewOpenAI"))
        check("연결 점검은 셀 순서를 안내", "아직 실행하지 않은 셀" in find("def check_connection"), find("def check_connection"))
        check("팁 데이터를 못 받으면 안내하고 멈춤", "팁 데이터를 내려받지 못했어요" in find("load_dataset"), find("load_dataset"))
        check("키 없이는 요청하지 않음", len(FakeOpenAI.requests) == before)

    print("\n[데모 노트북: 셀을 건너뛰었을 때]")
    before = len(FakeOpenAI.requests)
    with Runner(demo_path, {**env, "OPENAI_API_KEY": " sk-test\n-dummy "}) as r:
        cells = {cell.metadata["id"]: cell for cell in r.nb.cells}
        for name, ids, message in SKIPPED:
            r.code("%reset -f")
            text = [r.run(cells[i]) for i in ids][-1]
            check(name, message in text and "is not defined" not in text, text)
        check("건너뛴 경우에는 요청하지 않음", len(FakeOpenAI.requests) == before)
        r.code("%reset -f")
        text = [r.run(cells[i]) for i in ("ohPMkz4zDqxz", "MhByl8oxEJFH")] and r.code("print(OPENAI_API_KEY)")
        check("키 안의 공백과 줄바꿈을 없앰", text.strip() == "sk-test-dummy", text)

    print("\n[활동 노트북]")
    FakeOpenAI.stray.clear()
    before = len(FakeOpenAI.requests)
    with Runner(check_path, env) as r:
        outputs = [r.run(cell) for cell in list(r.nb.cells)]
        joined = "\n".join(outputs)
        quoted = json.loads(r.code("import json\nprint(json.dumps(AI_ANSWERS))"))
        guess = r.code("check_guess(['japan', ' Canada '], list(top5_happy['country']))")
    check("모든 셀이 멈추지 않고 실행됨", "멈춤:" not in joined, joined)
    check("AI를 부르지 않고 인터넷 요청도 없음", len(FakeOpenAI.requests) == before and not FakeOpenAI.stray, FakeOpenAI.stray)
    check("AI 라이브러리와 설치 명령이 없음", not any(w in c.source for c in activity.cells if c.cell_type == "code" for w in ("import openai", "pandasai", "pip install")))
    check("예상 비교", "2곳 가운데 1곳" in guess, guess)
    stored = "\n".join(output_text(c) for c in activity.cells if c.cell_type == "code")
    numbers = ("0.26달러", "0.19", "0.09", "0.68", "Japan, Germany")
    check("저장된 계산 결과가 다시 계산한 것과 같음", all(n in stored and n in joined for n in numbers), joined)

    answers = {}
    for cell in demo.cells:
        for out in cell.get("outputs", []):
            text = out.get("data", {}).get("text/plain", "")
            if out.output_type == "execute_result" and text[:1] in "'\"":
                answers[ast.literal_eval(cell.source[cell.source.index(",") + 1:-1].replace("prompt=", "").strip())] = ast.literal_eval(text)
    markdown = "\n".join(c.source for c in activity.cells if c.cell_type == "markdown")
    check("데모에 2023년 답 7개와 그림 4개가 남아 있음", len(answers) == 7
          and sum("image/png" in o.get("data", {}) for c in demo.cells for o in c.get("outputs", [])) == 4, len(answers))
    for key, quote in quoted.items():
        question = next((q for q, a in answers.items() if a == quote), None)
        check(f"인용한 답이 데모와 같음: {key}", question is not None and f"> {quote}" in markdown and question in markdown, quote)

    server.shutdown()
    print(f"\n파이썬 {sys.version.split()[0]}: " + ("모두 통과했어요." if not failures else f"실패 {len(failures)}개: {', '.join(failures)}"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
