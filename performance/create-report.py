import argparse
import csv
import html
import json
import math
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path


BASE = Path(__file__).resolve().parent
RAW = BASE / "raw-results"
SCENARIOS = {
    "pricing": "Tạo đề nghị và tính phí",
    "offer": "Chuyển đề nghị thành hợp đồng",
    "search": "Tìm kiếm đề nghị/hợp đồng",
}
VUS_LEVELS = (1, 10, 50, 100)


def load_results():
    rows = []
    for scenario, label in SCENARIOS.items():
        for vus in VUS_LEVELS:
            summary_path = RAW / f"{scenario}-{vus}-summary.json"
            if not summary_path.is_file():
                raise FileNotFoundError(f"Thiếu summary kiểm thử: {summary_path}")

            summary = json.loads(summary_path.read_text(encoding="utf-8-sig"))
            metrics = summary["metrics"]
            duration = metrics["http_req_duration"]
            iteration_duration = metrics["iteration_duration"]
            requests = metrics["http_reqs"]
            iterations = metrics["iterations"]
            failed = metrics["http_req_failed"]
            checks = metrics["checks"]
            threshold_result = failed.get("thresholds", {}).get("rate<0.01")
            if isinstance(threshold_result, dict):
                threshold_ok = threshold_result.get("ok")
            elif isinstance(threshold_result, bool):
                threshold_ok = threshold_result
            else:
                threshold_ok = None

            row = {
                "test_run_id": f"RUN-20261122-{scenario}-{vus}",
                "scenario": scenario,
                "function": label,
                "vus_configured": vus,
                "vus_max_observed": metrics.get("vus_max", {}).get("max"),
                "iterations": int(iterations["count"]),
                "http_requests": int(requests["count"]),
                "http_requests_per_second": requests["rate"],
                "http_p95_ms": duration["p(95)"],
                "http_avg_ms": duration["avg"],
                "iteration_p95_ms": iteration_duration["p(95)"],
                "iteration_avg_ms": iteration_duration["avg"],
                "http_failed_rate": failed["value"],
                "checks_passed": int(checks["passes"]),
                "checks_failed": int(checks["fails"]),
                "http_failed_threshold_ok": threshold_ok,
            }
            if row["iterations"] != 20 * vus:
                raise ValueError(f"Số iteration không khớp cấu hình: {summary_path}")
            if row["http_requests"] != row["iterations"] * (2 if scenario == "offer" else 1):
                raise ValueError(f"Số HTTP request không khớp kịch bản: {summary_path}")
            rows.append(row)
    return rows


def write_csv(rows):
    output = BASE / "ket-qua-12-kich-ban.csv"
    fields = list(rows[0].keys())
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return output


def write_manifest(rows):
    output = RAW / "test-run-manifest.json"
    manifest = []
    for row in rows:
        manifest.append(
            {
                "testRunId": row["test_run_id"],
                "functionName": row["scenario"],
                "vus": row["vus_configured"],
                "summaryFile": f'{row["scenario"]}-{row["vus_configured"]}-summary.json',
                "rawJsonFile": f'{row["scenario"]}-{row["vus_configured"]}.json',
                "iterations": row["iterations"],
                "httpRequests": row["http_requests"],
                "p95Seconds": row["http_p95_ms"] / 1000,
                "errorRatePercent": row["http_failed_rate"] * 100,
                "throughputReqPerSec": row["http_requests_per_second"],
                "checksPassed": row["checks_passed"],
                "checksFailed": row["checks_failed"],
                "httpFailedThresholdOk": row["http_failed_threshold_ok"],
            }
        )
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output


def svg_chart(rows, metric, title, unit, color):
    width, height = 900, 360
    left, top, plot_width, plot_height = 78, 35, 770, 245
    values = [row[metric] for row in rows]
    maximum = max(values)
    step = 50 if maximum > 100 else 25
    ceiling = math.ceil(maximum / step) * step
    ceiling = max(ceiling, step)
    x_positions = [left + index * plot_width / 3 for index in range(4)]
    colors = {"pricing": "#2474b5", "offer": "#d35d32", "search": "#29936d"}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">',
        "<rect width='100%' height='100%' fill='white'/>",
        f"<text x='{width / 2}' y='22' text-anchor='middle' font-size='18' font-weight='bold'>{html.escape(title)}</text>",
    ]
    for tick in range(5):
        value = ceiling * tick / 4
        y = top + plot_height - plot_height * tick / 4
        parts.append(f"<line x1='{left}' y1='{y:.1f}' x2='{left + plot_width}' y2='{y:.1f}' stroke='#d9e0e8'/>")
        parts.append(f"<text x='{left - 10}' y='{y + 4:.1f}' text-anchor='end' font-size='12' fill='#444'>{value:.0f}</text>")
    for index, vus in enumerate(VUS_LEVELS):
        x = x_positions[index]
        parts.append(f"<text x='{x:.1f}' y='{top + plot_height + 22}' text-anchor='middle' font-size='12'>{vus}</text>")
    parts.append(f"<text x='{left + plot_width / 2}' y='{height - 12}' text-anchor='middle' font-size='12'>Virtual Users (VUs)</text>")
    parts.append(f"<text transform='translate(17 {top + plot_height / 2}) rotate(-90)' text-anchor='middle' font-size='12'>{html.escape(unit)}</text>")

    for scenario, label in SCENARIOS.items():
        series = [row for row in rows if row["scenario"] == scenario]
        points = []
        for row in series:
            index = VUS_LEVELS.index(row["vus_configured"])
            x = x_positions[index]
            y = top + plot_height - plot_height * row[metric] / ceiling
            points.append(f"{x:.1f},{y:.1f}")
            parts.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='4' fill='{colors[scenario]}'/>")
        parts.append(f"<polyline points='{' '.join(points)}' fill='none' stroke='{colors[scenario]}' stroke-width='3'/>")

    for index, (scenario, label) in enumerate(SCENARIOS.items()):
        x = left + index * 250
        parts.append(f"<line x1='{x}' y1='328' x2='{x + 24}' y2='328' stroke='{colors[scenario]}' stroke-width='3'/>")
        parts.append(f"<text x='{x + 31}' y='332' font-size='12'>{html.escape(label)}</text>")
    parts.append("</svg>")
    return "".join(parts)


def make_html(rows):
    generated = datetime.now().strftime("%d/%m/%Y")
    table_rows = []
    for index, row in enumerate(rows, 1):
        threshold = "Không đạt theo summary" if row["http_failed_threshold_ok"] is False else (
            "Đạt" if row["http_failed_threshold_ok"] is True else "Không có dữ liệu"
        )
        table_rows.append(
            "<tr>"
            f"<td>{index}</td>"
            f"<td class='left'>{html.escape(row['function'])}<br><small>{html.escape(row['test_run_id'])}</small></td>"
            f"<td>{row['vus_configured']}</td>"
            f"<td>{row['iterations']:,}</td>"
            f"<td>{row['http_requests']:,}</td>"
            f"<td>{row['http_p95_ms']:.2f}</td>"
            f"<td>{row['http_failed_rate'] * 100:.2f}</td>"
            f"<td>{row['http_requests_per_second']:.2f}</td>"
            f"<td>{row['checks_passed']}/{row['checks_passed'] + row['checks_failed']}</td>"
            f"<td>{threshold}</td>"
            "</tr>"
        )

    analysis = []
    for scenario, label in SCENARIOS.items():
        series = [row for row in rows if row["scenario"] == scenario]
        low, high = series[0], series[-1]
        scale = high["http_requests_per_second"] / low["http_requests_per_second"]
        analysis.append(
            f"<li><b>{html.escape(label)}:</b> từ {low['http_p95_ms']:.2f} ms / "
            f"{low['http_requests_per_second']:.2f} req/s tại 1 VU lên "
            f"{high['http_p95_ms']:.2f} ms / {high['http_requests_per_second']:.2f} req/s "
            f"tại 100 VU; thông lượng HTTP tăng {scale:.1f} lần.</li>"
        )

    pricing = [row for row in rows if row["scenario"] == "pricing"]
    offer = [row for row in rows if row["scenario"] == "offer"]
    search = [row for row in rows if row["scenario"] == "search"]
    offer_10 = next(row for row in offer if row["vus_configured"] == 10)
    offer_50 = next(row for row in offer if row["vus_configured"] == 50)
    offer_100 = offer[-1]
    search_1, search_10 = search[0], search[1]
    all_checks = sum(row["checks_passed"] for row in rows)
    all_check_count = all_checks + sum(row["checks_failed"] for row in rows)
    all_requests = sum(row["http_requests"] for row in rows)
    mismatched_thresholds = sum(row["http_failed_threshold_ok"] is False for row in rows)

    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<title>Báo cáo phân tích kiểm thử hiệu suất - InsuranceMicroservices</title>
<style>
@page {{ size: A4 landscape; margin: 14mm 13mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: Arial, "Segoe UI", sans-serif; color:#202a35; font-size:10pt; line-height:1.42; }}
h1 {{ color:#123b63; text-align:center; font-size:22pt; margin:6px 0; }}
h2 {{ color:#14558a; font-size:15pt; margin:18px 0 7px; border-bottom:2px solid #d5e5f3; padding-bottom:4px; }}
h3 {{ color:#274b69; font-size:11.5pt; margin:12px 0 4px; }}
p {{ margin:5px 0 8px; }}
li {{ margin:3px 0; }}
.subtitle {{ text-align:center; color:#526579; font-size:12pt; }}
.meta {{ text-align:center; color:#596b7d; margin:12px 0 18px; }}
.card {{ background:#f0f6fb; border-left:4px solid #2878b8; padding:9px 12px; margin:9px 0; }}
.warning {{ background:#fff3d4; border:1px solid #ddbd64; padding:9px 12px; margin:9px 0; }}
.good {{ background:#edf8f1; border:1px solid #a6d6b5; padding:8px 11px; }}
.small {{ font-size:8.5pt; color:#526579; }}
.page-break {{ break-before: page; }}
table {{ border-collapse:collapse; width:100%; margin:8px 0; font-size:8pt; }}
th,td {{ border:1px solid #8a9baa; padding:5px 4px; text-align:center; }}
th {{ background:#dceaf5; color:#183c5b; }}
td.left {{ text-align:left; }}
tr:nth-child(even) {{ background:#f7f9fb; }}
small {{ color:#526579; font-size:7.3pt; }}
figure {{ margin:8px 0 14px; page-break-inside:avoid; }}
figure svg {{ width:100%; height:auto; border:1px solid #dce3e9; }}
.diagram {{ text-align:center; margin:12px 0; }}
.diagram svg {{ max-width:100%; height:auto; }}
.sources {{ font-size:8.5pt; }}
.evidence-banner {{ text-align:center; color:#123b63; background:#eaf3fb; border:1px solid #8db4d4; padding:8px; margin:12px auto; font-size:12pt; font-weight:bold; }}
.evidence {{ break-before:page; page-break-before:always; }}
.evidence figure {{ text-align:center; margin:10px auto 18px; break-inside:avoid; page-break-inside:avoid; }}
.evidence img {{ display:block; max-width:100%; max-height:145mm; object-fit:contain; margin:0 auto; border:1px solid #b8c5d0; }}
.evidence figcaption {{ margin-top:6px; font-size:9pt; color:#394c5e; }}
</style></head><body>
<h1>BÁO CÁO PHÂN TÍCH KẾT QUẢ KIỂM THỬ</h1>
<div class="subtitle">Đánh giá hiệu suất kiến trúc phần mềm — InsuranceMicroservices</div>
<div class="evidence-banner">Sinh viên sử dụng kết quả thực hiện bài thực hành số 11</div>
<div class="meta">Ngày lập: {generated} &nbsp;|&nbsp; Dữ liệu kiểm thử: 22/11/2026 &nbsp;|&nbsp; Công cụ: Grafana k6 2.4.0</div>

<h2>1. Tóm tắt kiến trúc và môi trường kiểm thử</h2>
<p>InsuranceMicroservices là hệ thống bảo hiểm theo kiến trúc microservices: các dịch vụ nghiệp vụ ASP.NET Core/.NET 8, frontend Blazor WebAssembly và Vue, API Gateway Ocelot, service discovery Eureka, PostgreSQL, Elasticsearch và RabbitMQ. Nghiệp vụ trong báo cáo tập trung vào PricingService, PolicyService và PolicySearchService.</p>
<div class="diagram">
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 155" role="img" aria-label="Sơ đồ kiến trúc và phạm vi kiểm thử">
<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto"><path d="M0,0 L0,6 L9,3 z" fill="#62798e"/></marker></defs>
<rect x="12" y="46" width="145" height="58" rx="8" fill="#eaf3fb" stroke="#3678ad"/><text x="84" y="70" text-anchor="middle" font-size="13">Web clients</text><text x="84" y="90" text-anchor="middle" font-size="11">Vue / Blazor</text>
<rect x="205" y="46" width="155" height="58" rx="8" fill="#eaf3fb" stroke="#3678ad"/><text x="282" y="70" text-anchor="middle" font-size="13">API Gateway</text><text x="282" y="90" text-anchor="middle" font-size="11">Ocelot</text>
<rect x="410" y="15" width="168" height="45" rx="8" fill="#eaf7ef" stroke="#36895c"/><text x="494" y="43" text-anchor="middle" font-size="12">PricingService</text>
<rect x="410" y="67" width="168" height="45" rx="8" fill="#fff1e9" stroke="#c76b3b"/><text x="494" y="95" text-anchor="middle" font-size="12">PolicyService</text>
<rect x="410" y="119" width="168" height="30" rx="8" fill="#f3effb" stroke="#7d64a8"/><text x="494" y="139" text-anchor="middle" font-size="12">PolicySearchService</text>
<rect x="675" y="30" width="132" height="45" rx="8" fill="#f2f5f7" stroke="#718291"/><text x="741" y="58" text-anchor="middle" font-size="12">PostgreSQL</text>
<rect x="675" y="91" width="132" height="45" rx="8" fill="#f2f5f7" stroke="#718291"/><text x="741" y="119" text-anchor="middle" font-size="12">Elasticsearch</text>
<rect x="858" y="30" width="130" height="45" rx="8" fill="#f2f5f7" stroke="#718291"/><text x="923" y="58" text-anchor="middle" font-size="12">RabbitMQ</text>
<line x1="157" y1="75" x2="205" y2="75" stroke="#62798e" stroke-width="2" marker-end="url(#arrow)"/>
<line x1="360" y1="65" x2="410" y2="38" stroke="#62798e" stroke-width="2" marker-end="url(#arrow)"/>
<line x1="360" y1="75" x2="410" y2="89" stroke="#62798e" stroke-width="2" marker-end="url(#arrow)"/>
<line x1="360" y1="84" x2="410" y2="134" stroke="#62798e" stroke-width="2" marker-end="url(#arrow)"/>
<line x1="578" y1="40" x2="675" y2="48" stroke="#62798e" stroke-width="2" marker-end="url(#arrow)"/>
<line x1="578" y1="88" x2="675" y2="54" stroke="#62798e" stroke-width="2" marker-end="url(#arrow)"/>
<line x1="578" y1="132" x2="675" y2="112" stroke="#62798e" stroke-width="2" marker-end="url(#arrow)"/>
<line x1="578" y1="85" x2="858" y2="52" stroke="#a1acb6" stroke-dasharray="5,5"/>
<text x="500" y="9" text-anchor="middle" font-size="10" fill="#a34a28">k6 đo trực tiếp 3 API; không đi qua Gateway</text>
</svg></div>
<p><b>Môi trường theo hồ sơ kiểm thử:</b> máy Lenovo 21JK00H5VN, Windows 11 64-bit (build 10.0.26200), Intel Core i5-13420H (8 nhân/12 luồng), RAM 16 GB; .NET SDK 9.0.305, PostgreSQL 17, Elasticsearch 7.16.3, RabbitMQ 4.4.1. k6 và các service chạy cùng máy, gọi qua localhost/loopback.</p>
<p>k6 chạy 12 lượt với 1/10/50/100 VUs, shared-iterations, 20 iteration mỗi VU và sleep 0,1 giây. Pricing dùng POST /api/Pricing; chuyển đổi dùng POST /api/Offer rồi POST /api/Policy trong cùng iteration; tìm kiếm dùng GET /api/PolicySearch?q=POL. Các URL kiểm thử là cổng trực tiếp của service, không phải địa chỉ Gateway. Với luồng offer, throughput trong bảng là HTTP request/giây và có hai request cho mỗi iteration.</p>

<h2>2. Bảng tổng hợp kết quả của 12 kịch bản kiểm thử</h2>
<table><thead><tr><th>#</th><th>Chức năng / Test Run ID</th><th>VUs</th><th>Iterations</th><th>HTTP req</th><th>p95 HTTP (ms)</th><th>Error (%)</th><th>Throughput (req/s)</th><th>Check 2xx</th><th>Threshold k6</th></tr></thead>
<tbody>{''.join(table_rows)}</tbody></table>
<p class="small">p95 và throughput được lấy trực tiếp từ từng summary JSON. Error (%) là giá trị metric http_req_failed. Check 2xx là số check trong k6 (một check mỗi iteration; luồng offer có hai HTTP request mỗi iteration). Threshold là trạng thái `rate&lt;0.01` được lưu trong summary, không được suy ra từ error rate.</p>
<div class="warning"><b>Lưu ý quan trọng về tính nhất quán dữ liệu:</b> Cả {len(rows)} summary đều ghi http_req_failed.value = 0 (0,00%) và tổng số check là {all_checks}/{all_check_count} pass, nhưng đồng thời ghi threshold `rate&lt;0.01` là <b>không đạt ({mismatched_thresholds}/{len(rows)} lượt)</b>. Hai trường này mâu thuẫn. Báo cáo giữ nguyên cả hai kết quả; cần kiểm tra log kết thúc k6/cấu hình phiên bản hoặc chạy lại trước khi khẳng định tiêu chí ngưỡng đã đạt. Không thể dùng riêng giá trị 0,00% để bỏ qua trạng thái threshold bị fail.</div>

<div class="page-break"></div>
<h2>3. Phân tích kết quả kiểm thử</h2>
<ul>{''.join(analysis)}</ul>
<ul>
<li><b>Pricing:</b> p95 tăng từ {pricing[0]['http_p95_ms']:.2f} ms lên {pricing[-1]['http_p95_ms']:.2f} ms; throughput tại 100 VUs đạt {pricing[-1]['http_requests_per_second']:.2f} req/s. Độ trễ p95 thay đổi ít hơn mức tăng tải so với luồng offer.</li>
<li><b>Offer → Policy:</b> p95 tăng từ {offer_10['http_p95_ms']:.2f} ms tại 10 VUs lên {offer_50['http_p95_ms']:.2f} ms tại 50 VUs và {offer_100['http_p95_ms']:.2f} ms tại 100 VUs. Throughput tăng chậm hơn tải từ 50 lên 100 VUs; đây là dấu hiệu cần điều tra độ trễ đuôi và giới hạn tài nguyên, chưa đủ để quy kết nguyên nhân cụ thể.</li>
<li><b>Search:</b> p95 tại 1 VU là {search_1['http_p95_ms']:.2f} ms, cao hơn mức {search_10['http_p95_ms']:.2f} ms tại 10 VUs. Vì mỗi lượt chỉ có 20 iteration/VU và không có lượt warm-up riêng, cần lặp lại để phân biệt ảnh hưởng khởi tạo/cache với biến động mẫu.</li>
<li><b>Độ tin cậy của kết luận:</b> mọi check 2xx của kịch bản đều pass, nhưng mâu thuẫn threshold nêu trên khiến trạng thái đạt ngưỡng tự động chưa được xác nhận.</li>
</ul>

<h2>4. So sánh kết quả kiểm thử và các biểu đồ minh họa</h2>
<figure>{svg_chart(rows, 'http_p95_ms', 'So sánh p95 độ trễ HTTP', 'p95 (ms)', '#2474b5')}</figure>
<figure>{svg_chart(rows, 'http_requests_per_second', 'So sánh thông lượng HTTP', 'HTTP requests/second', '#2474b5')}</figure>
<p class="small">Mỗi điểm là một summary của một lần chạy độc lập. Thông lượng của luồng offer tính cả hai HTTP request/iteration, nên không so sánh trực tiếp như số giao dịch nghiệp vụ/giây với hai luồng một request.</p>

<h2>5. Đánh giá hiệu suất kiến trúc phần mềm hiện tại</h2>
<div class="good"><b>Đánh giá:</b> trong điều kiện localhost và số liệu được cung cấp, Pricing và Search duy trì p95 dưới 100 ms ở mức tải cao nhất 100 VUs; luồng chuyển offer/policy có p95 request gần 0,49 giây và tăng rõ sau 10 VUs. Kết quả cho thấy hai API đơn lẻ có khả năng xử lý tải thử nghiệm tốt hơn luồng nghiệp vụ liên dịch vụ. Đây là đánh giá có điều kiện, không phải SLA hoặc năng lực production đã được chứng nhận.</div>
<p>Phạm vi kiểm thử chưa bao gồm Gateway, Eureka, frontend, lưu lượng mạng phân tán, tải hỗn hợp nhiều nghiệp vụ, thời gian chạy dài, tăng/giảm tải theo bậc hoặc nhiều lần lặp thống kê. Cùng máy chạy k6 và backend làm kết quả nhạy với tranh chấp CPU/RAM và không mô phỏng topology production. Không có số đo CPU, bộ nhớ, GC, pool kết nối, truy vấn DB hay Elasticsearch để xác định điểm nghẽn.</p>

<h2>6. Phân tích các nguyên nhân ảnh hưởng đến hiệu suất</h2>
<ol>
<li><b>Chuỗi xử lý liên dịch vụ:</b> script gọi Pricing/Offer rồi Policy theo thứ tự; tổng thời gian iteration chịu ảnh hưởng nhiều bước và nhiều service. p95 trong bảng là p95 của từng HTTP request, không phải p95 end-to-end của giao dịch offer.</li>
<li><b>Đường xử lý dữ liệu:</b> PolicyService dùng NHibernate/PostgreSQL và client HTTP tới PricingService; thao tác ghi, mapping, serialization và giao tiếp nội bộ đều có thể cộng thêm độ trễ. Cần đo từng span trước khi kết luận thành phần nào chi phối.</li>
<li><b>Hành vi tải lỗi:</b> PricingClient có retry tối đa 3 lần với khoảng chờ 3 giây khi gặp HttpRequestException. Điều này có thể làm tăng tail latency khi có lỗi mạng/dịch vụ, nhưng không chứng minh là nguyên nhân của số liệu hiện tại.</li>
<li><b>Tìm kiếm:</b> PolicySearchService truy vấn Elasticsearch với multi-match, fuzziness AUTO và giới hạn 10 kết quả; độ trễ phụ thuộc mapping, index, dữ liệu và tài nguyên Elasticsearch.</li>
<li><b>Thiết kế phép đo:</b> 20 iteration/VU, không có warm-up và mỗi mức tải chạy độc lập; lượt 1 VU có mẫu nhỏ. Kịch bản offer phát sinh hai HTTP request nhưng check 2xx chỉ đánh giá response cuối iteration.</li>
<li><b>Tài nguyên thử nghiệm:</b> k6, các service và hạ tầng cùng máy tính; cạnh tranh tài nguyên có thể giới hạn throughput và làm độ trễ tăng, nhất là khi tăng VUs.</li>
</ol>
<p>Các mục trên là yếu tố kiến trúc/phương pháp có căn cứ từ script và mã nguồn; chưa có profiling để xác nhận quan hệ nhân quả. Đề xuất chạy lại sau khi đối chiếu threshold, bổ sung warm-up và nhiều lần lặp, ghi p95 end-to-end theo iteration, rồi thu thập CPU/RAM/GC, connection pool, thời gian DB và Elasticsearch theo từng service/span.</p>

<h2>7. Kết luận chung</h2>
<p>Bộ dữ liệu có đủ 12 lượt kiểm thử, tổng cộng {all_requests:,} HTTP request; các check nghiệp vụ 2xx đều pass. Pricing và Search thể hiện độ trễ thấp ở tải 100 VUs trong môi trường cục bộ; luồng chuyển đổi offer/policy là luồng cần ưu tiên theo dõi vì p95 tăng nhanh sau 10 VUs. Tuy nhiên, summary k6 đồng thời báo threshold `rate&lt;0.01` không đạt ở cả 12 lượt dù metric lỗi bằng 0, nên chưa thể kết luận hệ thống thỏa tiêu chí lỗi. Cần giải quyết mâu thuẫn này và thực hiện kiểm thử có quan sát tài nguyên trước khi xác nhận hiệu suất kiến trúc hoặc ngoại suy ra production.</p>

<section class="evidence">
<h2>Minh chứng ảnh chụp từ kết quả Bài thực hành 11</h2>
<p>Các ảnh dưới đây là tệp minh chứng đã lưu cùng bộ dữ liệu kiểm thử trong thư mục <code>performance/screenshots</code>. Bảng số liệu báo cáo được tính từ 12 summary JSON gốc có Test Run ID; ảnh tổng hợp dùng để đối chiếu trực quan, không thay thế dữ liệu JSON.</p>
<figure><img src="screenshots/05-k6-results.png" alt="Ảnh chụp bảng kết quả kiểm thử k6 của 12 lượt"><figcaption><b>Hình 1.</b> Ảnh chụp minh chứng tổng hợp k6: Test Run ID, VUs, p95, tỷ lệ lỗi và throughput của ba nhóm kịch bản. Đối chiếu từng số chính xác với <code>raw-results/*-summary.json</code>.</figcaption></figure>
<figure><img src="screenshots/03-elasticsearch.png" alt="Ảnh chụp Elasticsearch cluster metadata"><figcaption><b>Hình 2.</b> Elasticsearch trả về cluster metadata và phiên bản 7.16.3 trong môi trường thử nghiệm.</figcaption></figure>
<figure><img src="screenshots/04-search-result.png" alt="Ảnh chụp kết quả tìm kiếm policy"><figcaption><b>Hình 3.</b> Phản hồi dữ liệu tìm kiếm policy P-00001 được ghi nhận trong bộ minh chứng của Bài thực hành 11.</figcaption></figure>
</section>
<p class="sources"><b>Tệp dữ liệu nộp kèm:</b> `ket-qua-12-kich-ban.csv` (bảng số liệu đã chuẩn hóa); `raw-results/*-summary.json` (12 summary gốc); `raw-results/*-*.json` (12 raw k6); `raw-results/test-run-manifest.json` (manifest cập nhật từ summary); `performance-k6.js` và `run-performance.ps1` (script kiểm thử); `create-report.py` (tạo CSV/HTML/PDF và manifest).</p>
</body></html>"""


def find_edge():
    candidates = [
        shutil.which("msedge"),
        os.path.join(os.environ.get("PROGRAMFILES(X86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    raise FileNotFoundError("Không tìm thấy Microsoft Edge để xuất PDF; dùng --html-only hoặc cài Edge.")


def write_pdf(html_path, pdf_path):
    edge = find_edge()
    with tempfile.TemporaryDirectory(prefix="insurance-report-edge-") as profile:
        command = [
            edge,
            "--headless",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile}",
            f"--print-to-pdf={pdf_path}",
            html_path.resolve().as_uri(),
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=120)
    if result.returncode != 0 or not pdf_path.is_file() or pdf_path.stat().st_size < 1000:
        raise RuntimeError(f"Xuất PDF thất bại: {result.stderr[-1500:]}")
    return pdf_path


def main():
    parser = argparse.ArgumentParser(description="Tạo báo cáo, CSV và manifest từ summary k6 gốc.")
    parser.add_argument("--html-only", action="store_true", help="Không xuất PDF bằng Microsoft Edge.")
    args = parser.parse_args()

    rows = load_results()
    csv_path = write_csv(rows)
    manifest_path = write_manifest(rows)
    html_path = BASE / "Bao-cao-kiem-chung.html"
    html_path.write_text(make_html(rows), encoding="utf-8")
    outputs = [csv_path, manifest_path, html_path]
    if not args.html_only:
        outputs.append(write_pdf(html_path, BASE / "Bao-cao-kiem-chung.pdf"))
    for output in outputs:
        print(f"Created: {output}")


if __name__ == "__main__":
    main()
