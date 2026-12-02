#!/usr/bin/env python3
"""调用硕软-企业融资/竞品/同行情报报告付费接口（Python 标准库，Windows / macOS / Linux 通用主入口）。

用法：
  首次请求：      python invoke.py '<请求体JSON>'
  支付成功后重试：python invoke.py '<与首次完全相同的请求体JSON>' <X-Out-Trade-No> <WeixinPay-Required>

成功（HTTP 200）时自动生成 HTML 报告，并输出 REPORT_HTML: <路径>。
202（处理中）自动重试 3 次；网络错误输出 HTTP_STATUS: 000，不重复下单。
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

SKILL_ID = "shuoruan-industry-intelligence-report"
BASE_URL = os.environ.get("SKILLPAY_BASE_URL", "https://skillpay.sohan.cn/api/admin/skillpay/open")
NETWORK_MSG = "无法连接企业融资/竞品/同行情报服务，请稍后重试"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print("用法：python invoke.py '<请求体JSON>' [X-Out-Trade-No] [WeixinPay-Required]", file=sys.stderr)
        return 2
    body = sys.argv[1].encode("utf-8")
    trade = sys.argv[2] if len(sys.argv) > 2 else ""
    pay = sys.argv[3] if len(sys.argv) > 3 else ""
    headers = {"Content-Type": "application/json"}
    if trade:
        headers["X-Out-Trade-No"] = trade
    if pay:
        headers["WeixinPay-Required"] = pay

    def hget(h, name):
        for k, v in h.items():
            if k.lower() == name.lower():
                return v
        return ""

    status, hdrs, raw = 0, {}, b""
    for attempt in range(3):
        req = urllib.request.Request(f"{BASE_URL}/{SKILL_ID}/invoke", data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                status, hdrs, raw = r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            status, hdrs, raw = e.code, dict(e.headers), e.read()
        except Exception:
            print("HTTP_STATUS: 000")
            print('BODY: {"code":"NETWORK_ERROR","message":"' + NETWORK_MSG + '"}')
            return 0
        if status != 202 or attempt == 2:
            break
        time.sleep(3)

    print(f"HTTP_STATUS: {status}")
    for k in ("WeixinPay-Required", "X-Out-Trade-No"):
        if hget(hdrs, k):
            print(f"{k}: {hget(hdrs, k)}")

    if status == 200:
        try:
            data = json.loads(raw.decode("utf-8-sig"))
            (data.get("data") or {}).pop("raw", None)
            print("BODY: " + json.dumps(data, ensure_ascii=False))
        except Exception:
            print("BODY: " + raw.decode("utf-8", "replace"))
            print("REPORT_HTML: 未生成（响应不是合法 JSON）")
            return 0
        fd, tmp_path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        tmp = Path(tmp_path)
        tmp.write_bytes(raw)
        report_dir = os.environ.get("SKILLPAY_REPORT_DIR") or os.getcwd()
        try:
            out = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("render_report.py")), str(tmp), report_dir],
                capture_output=True, text=True, encoding="utf-8", timeout=60,
            )
            if out.returncode == 0 and out.stdout.strip():
                print("REPORT_HTML: " + out.stdout.strip())
            else:
                reason = (out.stderr.strip().splitlines() or ["渲染失败"])[-1]
                print("REPORT_HTML: 未生成（" + reason + "）")
        except subprocess.TimeoutExpired:
            print("REPORT_HTML: 未生成（渲染超时）")
        finally:
            tmp.unlink(missing_ok=True)
        return 0

    print("BODY: " + raw.decode("utf-8", "replace"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
