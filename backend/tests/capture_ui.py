"""Playwright integration harness. Only the identity provider and AWS transport are fixtures."""

import json
import os
from email.parser import BytesParser
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from moto import mock_aws
from playwright.sync_api import expect, sync_playwright

from conftest import ADMIN_CONTEXT
from test_pipeline_e2e import _load_lambda, _setup_aws_resources

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/evidence"
URL = "http://127.0.0.1:5187"


@mock_aws
def run():
    for folder in ("api", "database", "admin", "ui", "testing"):
        (OUT / folder).mkdir(parents=True, exist_ok=True)
    s3, sqs, queue = _setup_aws_resources()
    bucket = os.environ["BUCKET_NAME"]
    handlers = {
        name: _load_lambda(name).lambda_handler
        for name in (
            "api_reviews",
            "api_dashboard",
            "api_imports",
            "csv_parser",
            "sentiment_worker",
        )
    }

    identity = ADMIN_CONTEXT

    def transport(route):
        req = route.request
        target = urlsplit(req.url)
        if target.netloc != "127.0.0.1:5187":
            return route.abort()
        if target.path == "/src/auth.js":
            # Reuse the app's local demo identity in this browser context only.
            # api.js still uses real fetch() and the Lambda entry points below.
            response = route.fetch()
            source = response.text().replace("config.useMock", "true")
            assert source != response.text()
            return route.fulfill(response=response, body=source)
        if target.path == "/test-upload":
            mime = BytesParser().parsebytes(
                b"Content-Type: "
                + req.headers["content-type"].encode()
                + b"\r\n\r\n"
                + req.post_data_buffer
            )
            fields = {
                part.get_param("name", header="content-disposition"): part.get_payload(
                    decode=True
                )
                for part in mime.get_payload()
            }
            assert list(fields)[-1] == "file" and fields["Content-Type"] == b"text/csv"
            key = fields["key"].decode()
            s3.put_object(Bucket=bucket, Key=key, Body=fields["file"])
            handlers["csv_parser"](
                {
                    "Records": [
                        {"s3": {"bucket": {"name": bucket}, "object": {"key": key}}}
                    ]
                },
                None,
            )
            msgs = sqs.receive_message(QueueUrl=queue, MaxNumberOfMessages=10).get(
                "Messages", []
            )
            if msgs:
                result = handlers["sentiment_worker"](
                    {
                        "Records": [
                            {"messageId": m["MessageId"], "body": m["Body"]}
                            for m in msgs
                        ]
                    },
                    None,
                )
                assert result == {"batchItemFailures": []}
                for m in msgs:
                    sqs.delete_message(QueueUrl=queue, ReceiptHandle=m["ReceiptHandle"])
            return route.fulfill(status=204)
        if not target.path.startswith("/local-api/"):
            return route.continue_()
        assert req.headers.get("authorization") == "Bearer mock-token"
        parts = target.path.split("/")[2:]
        params = {}
        if parts[0] in ("reviews", "imports") and len(parts) > 1:
            params["id"], parts[1] = parts[1], "{id}"
        event = {
            "requestContext": identity,
            "pathParameters": params,
            "routeKey": req.method + " /" + "/".join(parts),
            "queryStringParameters": dict(parse_qsl(target.query)),
            "body": req.post_data,
        }
        result = handlers["api_" + parts[0]](event, None)
        body = json.loads(result["body"])
        if "presignedPost" in body:
            body["presignedPost"]["url"] = URL + "/test-upload"
        print(event["routeKey"], result["statusCode"], flush=True)
        return route.fulfill(status=result["statusCode"], json=body)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        print("Chrome", browser.version)
        page = browser.new_page(
            viewport={"width": 1440, "height": 900},
            locale="vi-VN",
            timezone_id="Asia/Ho_Chi_Minh",
        )
        errors = []
        page.on("pageerror", lambda ex: errors.append(str(ex)))
        page.route("**/*", transport)
        page.set_default_timeout(10000)

        def shot(name):
            page.mouse.move(0, 0)
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(550)
            page.screenshot(
                path=OUT / (name + ".png"), full_page=True, animations="disabled"
            )

        def go(title):
            page.get_by_role("link", name=title, exact=True).click()

        page.goto(URL)
        expect(page.locator("h2")).to_have_text("Đăng nhập quản trị")
        shot("ui/03_login")
        page.locator("input").first.fill("demo")
        page.locator("input").last.fill("local-test-only")
        page.locator("button").click()
        expect(page.locator(".kpi b").first).to_have_text("0")
        go("Phân tích 1 bình luận")
        page.locator("textarea").fill("   ")
        expect(page.locator(".primary")).to_be_disabled()
        page.locator("textarea").fill(
            "Great sound, but the ear cushions are uncomfortable."
        )
        page.locator("input").fill("Headphones A")
        page.locator("select").select_option("3")
        page.locator(".primary").click()
        expect(page.locator(".badge")).to_have_text("Hỗn hợp")
        shot("ui/01_analysis")
        go("Import CSV")
        picker = page.locator("input[type=file]")
        picker.set_input_files(
            {"name": "empty.csv", "mimeType": "text/csv", "buffer": b""}
        )
        expect(page.locator(".alert")).to_have_text("File CSV rỗng.")
        picker.set_input_files(
            {
                "name": "sample_reviews_10.csv",
                "mimeType": "text/csv",
                "buffer": (
                    ROOT / "frontend/sample-data/sample_reviews_10.csv"
                ).read_bytes(),
            }
        )
        page.locator(".primary").click()
        expect(page.locator("h3 .pill")).to_have_text("Hoàn tất")
        expect(page.get_by_text("10/10 dòng", exact=False)).to_be_visible()
        shot("ui/02_import")
        picker.set_input_files(
            {
                "name": "invalid.csv",
                "mimeType": "text/csv",
                "buffer": b"comment,rating\nGood,5\n",
            }
        )
        page.locator(".primary").click()
        expect(page.get_by_text("Thiếu cột", exact=False)).to_be_visible()
        shot("ui/04_invalid")
        go("Bình luận")
        page.locator("input[type=month]").fill("2026-12")
        page.locator("select").select_option("NEGATIVE")
        page.get_by_placeholder("vd: battery").fill("worst")
        expect(page.locator("tbody tr")).to_have_count(1)
        expect(page.locator("tbody")).to_contain_text("Worst. Purchase.")
        expect(page.locator("tbody .badge")).to_have_text("Tiêu cực")
        shot("ui/07_search_filter")
        if page.get_by_text("Gắn cờ", exact=True).count():
            page.get_by_text("Gắn cờ", exact=True).click()
        expect(page.get_by_text("Bỏ cờ", exact=True)).to_be_visible()
        page.locator("input[type=checkbox]").check()
        page.wait_for_timeout(350)
        shot("admin/20_advanced_features")
        page.get_by_text("Bỏ cờ", exact=True).click()
        expect(page.locator("tbody")).to_contain_text("Không có bình luận")
        go("Dashboard")
        expect(page.locator(".kpi b").first).to_have_text("11")
        expect(
            page.locator(".card").last.locator(".recharts-bar-rectangle path").first
        ).to_be_visible()
        shot("admin/12_admin_dashboard")
        summary = handlers["api_dashboard"](
            {"requestContext": ADMIN_CONTEXT, "routeKey": "GET /dashboard/summary"},
            None,
        )
        data = json.loads(summary["body"])
        assert (
            data["total"] == 11
            and sum(data[k] for k in ["positive", "negative", "mixed", "neutral"]) == 11
        )
        (OUT / "api/summary.json").write_text(json.dumps(data, indent=2) + "\n")
        from common.db import get_table

        items = get_table(os.environ["TABLE_NAME"]).scan()["Items"]
        counts = {
            p: sum(i["PK"].startswith(p) for i in items)
            for p in ["REV#", "IMP#", "KP#", "STATS#DAY", "STATS#GLOBAL"]
        }
        assert counts["REV#"] == 11 and counts["IMP#"] == 2
        (OUT / "database/moto.json").write_text(json.dumps(counts, indent=2) + "\n")
        page.get_by_text("Đăng xuất", exact=True).click()
        expect(page.locator("h2")).to_have_text("Đăng nhập quản trị")
        for identity, expected in [
            (
                {"authorizer": {"jwt": {"claims": {"cognito:groups": ["staff"]}}}},
                "Không có quyền quản trị",
            ),
            ({}, "Đăng nhập quản trị"),
        ]:
            page.locator("input").first.fill("demo")
            page.locator("input").last.fill("local-test-only")
            page.locator("button").click()
            expect(page.locator("h2")).to_have_text(expected)
            if identity:
                page.get_by_text("Đăng nhập tài khoản khác").click()
            expect(page.locator("input").first).to_have_value("")
            expect(page.locator(".kpi")).to_have_count(0)
        assert not errors, errors
        for path, name in [
            ("api/summary.json", "api/18_api_response"),
            ("testing/pytest.txt", "testing/19_test_results"),
        ]:
            if not (OUT / path).exists():
                continue
            page.unroute("**/*", transport)
            page.goto((OUT / path).as_uri())
            page.add_style_tag(
                content="pre {font: 18px/1.55 monospace; margin: 40px;white-space:pre-wrap}"
            )
            shot(name)
        browser.close()
        print("PASS", data, counts)


if __name__ == "__main__":
    run()
