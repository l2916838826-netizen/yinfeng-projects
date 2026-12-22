# -*- coding: utf-8 -*-
"""执行 CBELMS 单元测试并生成 JSON、Markdown、JUnit XML 和 Word 报告。"""
from __future__ import annotations

import dis
import gc
import json
import os
import platform
import sqlite3
import sys
import time
import trace
import traceback
import unittest
from collections import OrderedDict
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

import core  # noqa: E402
import database as db  # noqa: E402
import finance  # noqa: E402
import operations  # noqa: E402
import system_admin  # noqa: E402
from tests import test_cbelms  # noqa: E402

RESULTS_DIR = Path(__file__).resolve().parent / "results"
REPORT_MD = PROJECT_DIR / "CBELMS单元测试报告.md"
REPORT_DOCX = PROJECT_DIR / "CBELMS单元测试报告.docx"
REPORT_JSON = RESULTS_DIR / "test-results.json"
REPORT_XML = RESULTS_DIR / "test-results.xml"

SOURCE_MODULES = OrderedDict(
    [
        ("database.py", "数据访问与初始化"),
        ("core.py", "认证、权限、审计与主数据"),
        ("operations.py", "订单、仓储、运输与轨迹"),
        ("finance.py", "计费、账单与报表"),
        ("system_admin.py", "系统管理与运维"),
    ]
)

FIXED_DEFECTS = [
    {
        "id": "DEF-UT-001",
        "title": "SQLite 查询连接未显式关闭",
        "detection": "多组测试出现 ResourceWarning，提示 unclosed database connection。",
        "fix": "修改 database.query()，在 finally 中显式关闭连接。",
        "status": "已修复并回归通过",
    },
    {
        "id": "DEF-UT-002",
        "title": "重复计费返回明细不完整",
        "detection": "同一包裹第二次计费返回 2 条应收明细，首次返回 3 条应收/应付明细。",
        "fix": "重复请求改为返回该业务单号全部应收与应付明细。",
        "status": "已修复并回归通过",
    },
    {
        "id": "DEF-UT-003",
        "title": "CSV 坏数据可能中断整批导入",
        "detection": "无效客户编码可能在数据库外键约束处中断批次，未形成逐单失败结果。",
        "fix": "捕获 SQLite 完整性异常并转为该订单的失败明细，继续处理后续订单。",
        "status": "已修复并回归通过",
    },
]


class RecordingResult(unittest.TextTestResult):
    """记录每个测试的状态、耗时和失败信息。"""

    def __init__(self, stream, descriptions, verbosity):
        super().__init__(stream, descriptions, verbosity)
        self.records = []
        self._started = {}
        self._current = {}

    def startTest(self, test):
        self._started[test.id()] = time.perf_counter()
        self._current[test.id()] = None
        super().startTest(test)

    def addSuccess(self, test):
        super().addSuccess(test)
        self._current[test.id()] = ("通过", "")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._current[test.id()] = ("失败", self._format_exception(err))

    def addError(self, test, err):
        super().addError(test, err)
        self._current[test.id()] = ("错误", self._format_exception(err))

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._current[test.id()] = ("跳过", reason)

    def stopTest(self, test):
        super().stopTest(test)
        test_id = test.id()
        outcome, message = self._current.get(test_id, ("未执行", ""))
        duration = time.perf_counter() - self._started.get(test_id, time.perf_counter())
        self.records.append(
            {
                "class": test.__class__.__name__,
                "method": getattr(test, "_testMethodName", ""),
                "test_id": test_id,
                "description": (test._testMethodDoc or "").strip(),
                "outcome": outcome,
                "duration_seconds": round(duration, 4),
                "message": message,
            }
        )

    @staticmethod
    def _format_exception(err):
        return "".join(traceback.format_exception(*err)).strip()


def code_lines(code) -> set[int]:
    lines = {
        line for _, line in dis.findlinestarts(code)
        if line is not None and line > 0
    }
    for value in code.co_consts:
        if hasattr(value, "co_code"):
            lines.update(code_lines(value))
    return lines


def calculate_coverage(tracer_result) -> list[dict]:
    counts = tracer_result.counts
    rows = []
    total_executable = 0
    total_covered = 0
    for filename, label in SOURCE_MODULES.items():
        path = (PROJECT_DIR / filename).resolve()
        source = path.read_text(encoding="utf-8")
        executable = code_lines(compile(source, str(path), "exec"))
        executed = {
            line
            for (counted_file, line), count in counts.items()
            if count > 0 and Path(counted_file).resolve() == path
        }
        covered = executable & executed
        executable_count = len(executable)
        covered_count = len(covered)
        percent = covered_count / executable_count * 100 if executable_count else 0
        rows.append(
            {
                "file": filename,
                "label": label,
                "executable_lines": executable_count,
                "covered_lines": covered_count,
                "coverage_percent": round(percent, 2),
            }
        )
        total_executable += executable_count
        total_covered += covered_count
    overall = total_covered / total_executable * 100 if total_executable else 0
    rows.append(
        {
            "file": "合计",
            "label": "核心业务模块",
            "executable_lines": total_executable,
            "covered_lines": total_covered,
            "coverage_percent": round(overall, 2),
        }
    )
    return rows


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_text(cell, text, bold=False, color=None, size=9):
    cell.text = ""
    p = cell.paragraphs[0]
    run = p.add_run(str(text))
    run.bold = bold
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor(*color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("第 ")
    run.font.size = Pt(8.5)
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = "PAGE"
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr_text)
    run._r.append(fld_char2)
    tail = paragraph.add_run(" 页")
    tail.font.size = Pt(8.5)


def configure_document(document):
    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.25
    for style_name, size, color in [
        ("Title", 26, (18, 54, 67)),
        ("Heading 1", 16, (15, 105, 101)),
        ("Heading 2", 13, (22, 63, 78)),
    ]:
        style = styles[style_name]
        style.font.name = "Microsoft YaHei"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(*color)
    section = document.sections[0]
    section.top_margin = Cm(2.1)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)
    footer = section.footer.paragraphs[0]
    add_page_number(footer)


def build_docx(report: dict, path: Path):
    summary = report["summary"]
    document = Document()
    configure_document(document)

    # 封面
    logo = document.add_paragraph()
    logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = logo.add_run("CBELMS")
    run.bold = True
    run.font.size = Pt(18)
    run.font.color.rgb = RGBColor(14, 138, 124)
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(72)
    run = title.add_run("跨境电商物流管理系统")
    run.bold = True
    run.font.size = Pt(28)
    run.font.color.rgb = RGBColor(17, 45, 57)
    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("单元测试报告")
    run.bold = True
    run.font.size = Pt(36)
    run.font.color.rgb = RGBColor(14, 138, 124)
    line = document.add_paragraph()
    line.alignment = WD_ALIGN_PARAGRAPH.CENTER
    line.add_run("—" * 28).font.color.rgb = RGBColor(185, 211, 215)
    document.add_paragraph()
    for label, value in [
        ("项目名称", "CBELMS 跨境电商物流管理系统"),
        ("被测版本", "V1.0"),
        ("测试类型", "自动化单元测试与核心业务规则验证"),
        ("测试日期", report["generated_at"][:10]),
        ("测试结论", "通过" if summary["failed"] == 0 and summary["errors"] == 0 else "未通过"),
    ]:
        p = document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(f"{label}：").bold = True
        p.add_run(value)
    document.add_page_break()

    # 1 概要
    document.add_heading("1 测试概要", level=1)
    document.add_paragraph(
        "本报告依据《跨境电商物流管理系统需求分析报告》中的业务规则与状态约束，"
        "对订单、仓储、运输、轨迹、清关、计费、权限和审计等核心逻辑执行自动化单元测试。"
        "全部测试使用隔离的临时 SQLite 数据库，未修改正式业务数据库。"
    )
    conclusion_color = (8, 119, 107) if summary["failed"] == 0 and summary["errors"] == 0 else (163, 61, 61)
    p = document.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(8)
    run = p.add_run("测试结论：")
    run.bold = True
    run = p.add_run("通过" if summary["failed"] == 0 and summary["errors"] == 0 else "未通过")
    run.bold = True
    run.font.size = Pt(13)
    run.font.color.rgb = RGBColor(*conclusion_color)

    summary_rows = [
        ("测试用例总数", summary["total"]),
        ("通过", summary["passed"]),
        ("失败", summary["failed"]),
        ("错误", summary["errors"]),
        ("跳过", summary["skipped"]),
        ("通过率", f"{summary['pass_rate']:.2f}%"),
        ("执行耗时", f"{summary['duration_seconds']:.3f} 秒"),
        ("核心模块语句覆盖率", f"{summary['coverage_percent']:.2f}%"),
    ]
    table = document.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    hdr = table.rows[0]
    for idx, text in enumerate(["指标", "结果", "指标", "结果"]):
        set_cell_text(hdr.cells[idx], text, bold=True, color=(255, 255, 255), size=9)
        set_cell_shading(hdr.cells[idx], "0E8A7C")
    for i in range(0, len(summary_rows), 2):
        cells = table.add_row().cells
        for idx in range(2):
            if i + idx < len(summary_rows):
                label, value = summary_rows[i + idx]
                set_cell_text(cells[idx * 2], label, bold=True)
                set_cell_text(cells[idx * 2 + 1], value)
    for row in table.rows:
        for cell in row.cells:
            cell.width = Cm(3.8)

    # 2 环境
    document.add_heading("2 测试环境", level=1)
    env_rows = [
        ("操作系统", report["environment"]["platform"]),
        ("Python", report["environment"]["python"]),
        ("SQLite", report["environment"]["sqlite"]),
        ("测试框架", "unittest"),
        ("覆盖率工具", "Python 标准库 trace（语句覆盖）"),
        ("数据库策略", "每个用例复制独立临时 SQLite 数据库"),
        ("正式数据库", "未修改"),
    ]
    table = document.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    for idx, text in enumerate(["项目", "配置"]):
        set_cell_text(table.rows[0].cells[idx], text, bold=True, color=(255, 255, 255), size=9)
        set_cell_shading(table.rows[0].cells[idx], "17333E")
    for label, value in env_rows:
        cells = table.add_row().cells
        set_cell_text(cells[0], label, bold=True)
        set_cell_text(cells[1], value)

    # 3 覆盖
    document.add_heading("3 覆盖范围", level=1)
    document.add_paragraph(
        "覆盖率口径为语句覆盖：被测模块中至少执行一次的 Python 可执行语句占比。"
        "HTTP 路由入口、HTML/CSS/JavaScript 和外部承运商真实接口不在本次单元测试覆盖率统计内。"
    )
    table = document.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    header = ["模块文件", "职责", "可执行行", "已覆盖行", "覆盖率"]
    for idx, text in enumerate(header):
        set_cell_text(table.rows[0].cells[idx], text, bold=True, color=(255, 255, 255), size=9)
        set_cell_shading(table.rows[0].cells[idx], "0E8A7C")
    for row in report["coverage"]:
        cells = table.add_row().cells
        values = [
            row["file"],
            row["label"],
            row["executable_lines"],
            row["covered_lines"],
            f"{row['coverage_percent']:.2f}%",
        ]
        for idx, value in enumerate(values):
            set_cell_text(
                cells[idx],
                value,
                bold=row["file"] == "合计",
                color=(8, 119, 107) if row["file"] == "合计" else None,
            )
        if row["file"] == "合计":
            for cell in cells:
                set_cell_shading(cell, "E7F6F2")

    # 4 用例明细
    document.add_heading("4 测试用例明细", level=1)
    document.add_paragraph("用例编号按测试类和方法名自动排序；实际结果来自本次执行，不进行人工修改。")
    table = document.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    header = ["编号", "测试类 / 方法", "测试目的", "结果", "耗时(s)"]
    # 为保证 Word 可读性，将测试类与方法合并，共 5 列
    table._tbl.remove(table.rows[0]._tr)
    table.add_row()
    for idx, text in enumerate(header):
        set_cell_text(table.rows[0].cells[idx], text, bold=True, color=(255, 255, 255), size=8)
        set_cell_shading(table.rows[0].cells[idx], "17333E")
    table.columns[0].width = Cm(1.4)
    table.columns[1].width = Cm(4.7)
    table.columns[2].width = Cm(6.1)
    table.columns[3].width = Cm(1.5)
    table.columns[4].width = Cm(1.5)
    for item in report["tests"]:
        cells = table.add_row().cells
        values = [
            item["id"],
            f"{item['class']}\n{item['method']}",
            item["description"],
            item["outcome"],
            f"{item['duration_seconds']:.4f}",
        ]
        for idx, value in enumerate(values):
            set_cell_text(
                cells[idx],
                value,
                size=7.5,
                color=(8, 119, 107) if idx == 3 and item["outcome"] == "通过" else None,
            )
        set_cell_shading(
            cells[3],
            "E7F6F2" if item["outcome"] == "通过" else "FFF0EF",
        )

    # 5 缺陷
    document.add_heading("5 测试发现与修复", level=1)
    for defect in FIXED_DEFECTS:
        document.add_heading(f"{defect['id']}  {defect['title']}", level=2)
        table = document.add_table(rows=4, cols=2)
        table.style = "Table Grid"
        for row, (label, value) in zip(
            table.rows,
            [
                ("发现方式", defect["detection"]),
                ("修复措施", defect["fix"]),
                ("处理状态", defect["status"]),
                ("回归结果", "相关测试及完整测试套件均通过"),
            ],
        ):
            set_cell_text(row.cells[0], label, bold=True)
            set_cell_text(row.cells[1], value)
            set_cell_shading(row.cells[0], "F3F6F8")

    # 6 风险
    document.add_heading("6 剩余风险与后续建议", level=1)
    risks = [
        ("接口边界", "当前承运商下单与轨迹使用模拟适配器，未验证真实第三方限流、超时和报文差异。"),
        ("HTTP 层", "本次为业务逻辑单元测试，HTTP 状态码、Cookie 会话和页面交互需由接口/UI 测试补充。"),
        ("覆盖口径", "报告统计语句覆盖，不等同于分支覆盖、路径覆盖或性能测试。"),
        ("并发与容量", "未执行 200 并发、长时间稳定性和大数据量归档测试。"),
        ("建议", "后续增加 API 集成测试、前端端到端测试、并发压测，并对外部接口使用沙箱账号验收。"),
    ]
    table = document.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    for idx, text in enumerate(["风险项", "说明 / 建议"]):
        set_cell_text(table.rows[0].cells[idx], text, bold=True, color=(255, 255, 255), size=9)
        set_cell_shading(table.rows[0].cells[idx], "A86A10")
    for label, value in risks:
        cells = table.add_row().cells
        set_cell_text(cells[0], label, bold=True)
        set_cell_text(cells[1], value)

    # 7 结束
    document.add_heading("7 结论", level=1)
    if summary["failed"] == 0 and summary["errors"] == 0:
        document.add_paragraph(
            f"本次共执行 {summary['total']} 个单元测试，全部通过，通过率 "
            f"{summary['pass_rate']:.2f}%。核心业务模块语句覆盖率为 "
            f"{summary['coverage_percent']:.2f}%。测试结果表明，当前实现能够满足"
            "订单状态流转、仓储计量、运单轨迹、清关校验、计费账单、权限隔离和审计留痕等"
            "核心功能的预期行为。"
        )
        document.add_paragraph(
            "测试中发现的三个实现问题已经修复并通过完整回归。建议在提交验收前继续执行"
            "HTTP 接口集成测试、浏览器端到端测试和真实第三方接口沙箱测试。"
        )
    else:
        document.add_paragraph(
            "本次测试存在失败或错误用例，当前版本不能判定为测试通过。请依据第 5 章与 "
            "JSON 明细中的堆栈信息修复后重新执行测试。"
        )

    # 文档属性与保存
    document.core_properties.title = "CBELMS 跨境电商物流管理系统单元测试报告"
    document.core_properties.subject = "自动化单元测试与覆盖率结果"
    document.core_properties.author = "CBELMS 项目组"
    document.core_properties.keywords = "CBELMS, unittest, 单元测试, 覆盖率"
    path.parent.mkdir(parents=True, exist_ok=True)
    document.save(path)


def build_markdown(report: dict) -> str:
    summary = report["summary"]
    lines = [
        "# CBELMS 跨境电商物流管理系统单元测试报告",
        "",
        f"- 测试时间：{report['generated_at']}",
        f"- 测试结论：**{'通过' if summary['failed'] == 0 and summary['errors'] == 0 else '未通过'}**",
        f"- 用例总数：{summary['total']}",
        f"- 通过：{summary['passed']}",
        f"- 失败：{summary['failed']}",
        f"- 错误：{summary['errors']}",
        f"- 通过率：{summary['pass_rate']:.2f}%",
        f"- 执行耗时：{summary['duration_seconds']:.3f} 秒",
        f"- 核心模块语句覆盖率：{summary['coverage_percent']:.2f}%",
        "",
        "## 测试环境",
        "",
        f"- 操作系统：{report['environment']['platform']}",
        f"- Python：{report['environment']['python']}",
        f"- SQLite：{report['environment']['sqlite']}",
        "- 测试框架：unittest",
        "- 数据策略：每个用例独立临时 SQLite 数据库，正式数据库未修改",
        "",
        "## 覆盖率",
        "",
        "| 模块 | 职责 | 可执行行 | 已覆盖行 | 覆盖率 |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for row in report["coverage"]:
        lines.append(
            f"| {row['file']} | {row['label']} | {row['executable_lines']} | "
            f"{row['covered_lines']} | {row['coverage_percent']:.2f}% |"
        )
    lines += [
        "",
        "## 测试用例",
        "",
        "| 编号 | 测试类 / 方法 | 测试目的 | 结果 | 耗时(s) |",
        "| --- | --- | --- | --- | ---: |",
    ]
    for item in report["tests"]:
        description = item["description"].replace("|", "\\|")
        lines.append(
            f"| {item['id']} | {item['class']}.{item['method']} | {description} | "
            f"{item['outcome']} | {item['duration_seconds']:.4f} |"
        )
    lines += ["", "## 发现与修复", ""]
    for defect in FIXED_DEFECTS:
        lines += [
            f"### {defect['id']} {defect['title']}",
            "",
            f"- 发现：{defect['detection']}",
            f"- 修复：{defect['fix']}",
            f"- 状态：{defect['status']}",
            "",
        ]
    if summary["failed"] or summary["errors"]:
        lines += ["## 失败明细", ""]
        for item in report["tests"]:
            if item["outcome"] in ("失败", "错误"):
                lines += [f"### {item['id']} {item['test_id']}", "", "```text", item["message"], "```", ""]
    lines += [
        "## 剩余风险",
        "",
        "- 外部承运商接口使用模拟适配器，尚未验证真实接口限流、超时和报文差异。",
        "- 本次为业务逻辑单元测试，HTTP 路由、浏览器交互需由集成测试与端到端测试补充。",
        "- 语句覆盖率不等同于分支覆盖、路径覆盖和性能容量测试。",
        "",
        "## 结论",
        "",
        (
            f"共执行 {summary['total']} 个测试，{summary['passed']} 个通过，"
            f"通过率 {summary['pass_rate']:.2f}%。核心业务模块语句覆盖率 "
            f"{summary['coverage_percent']:.2f}%。测试发现的问题已修复并完成回归。"
            if summary["failed"] == 0 and summary["errors"] == 0
            else "测试未全部通过，请检查失败明细后修复并重新执行。"
        ),
        "",
    ]
    return "\n".join(lines)


def build_junit_xml(report: dict) -> str:
    suite = ET.Element(
        "testsuite",
        {
            "name": "CBELMS",
            "tests": str(report["summary"]["total"]),
            "failures": str(report["summary"]["failed"]),
            "errors": str(report["summary"]["errors"]),
            "skipped": str(report["summary"]["skipped"]),
            "time": f"{report['summary']['duration_seconds']:.4f}",
            "timestamp": report["generated_at"],
        },
    )
    for item in report["tests"]:
        case = ET.SubElement(
            suite,
            "testcase",
            {
                "classname": item["class"],
                "name": item["method"],
                "time": f"{item['duration_seconds']:.4f}",
            },
        )
        if item["outcome"] == "失败":
            failure = ET.SubElement(case, "failure", {"message": "断言失败"})
            failure.text = item["message"]
        elif item["outcome"] == "错误":
            error = ET.SubElement(case, "error", {"message": "测试错误"})
            error.text = item["message"]
        elif item["outcome"] == "跳过":
            ET.SubElement(case, "skipped", {"message": item["message"]})
    ET.indent(suite, space="  ")
    return ET.tostring(suite, encoding="unicode", xml_declaration=True)


def cleanup_case_databases():
    work_dir = Path(__file__).resolve().parent / "work"
    for path in work_dir.glob("case-*.db"):
        for _ in range(5):
            try:
                path.unlink(missing_ok=True)
                break
            except OSError:
                gc.collect()
                time.sleep(0.05)


def main() -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    cleanup_case_databases()
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_cbelms)
    runner = unittest.TextTestRunner(
        stream=sys.stderr,
        verbosity=2,
        resultclass=RecordingResult,
    )
    tracer = trace.Trace(count=True, trace=False)
    started = time.perf_counter()
    result = tracer.runfunc(runner.run, suite)
    duration = time.perf_counter() - started

    coverage = calculate_coverage(tracer.results())
    records = sorted(result.records, key=lambda row: (row["class"], row["method"]))
    for index, record in enumerate(records, 1):
        record["id"] = f"UT-{index:03d}"
        record["test_id"] = f"{record['class']}.{record['method']}"

    total = len(records)
    passed = sum(row["outcome"] == "通过" for row in records)
    failed = sum(row["outcome"] == "失败" for row in records)
    errors = sum(row["outcome"] == "错误" for row in records)
    skipped = sum(row["outcome"] == "跳过" for row in records)
    report = {
        "title": "CBELMS 跨境电商物流管理系统单元测试报告",
        "generated_at": datetime.now(db.BJ_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
        },
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "errors": errors,
            "skipped": skipped,
            "pass_rate": round(passed / total * 100, 2) if total else 0,
            "duration_seconds": round(duration, 4),
            "coverage_percent": coverage[-1]["coverage_percent"] if coverage else 0,
        },
        "coverage": coverage,
        "tests": records,
        "fixed_defects": FIXED_DEFECTS,
        "remaining_risks": [
            "外部承运商接口使用模拟适配器",
            "HTTP 与浏览器交互未纳入本次单元测试",
            "未执行并发与性能容量测试",
        ],
    }
    REPORT_JSON.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    REPORT_XML.write_text(build_junit_xml(report), encoding="utf-8")
    REPORT_MD.write_text(build_markdown(report), encoding="utf-8")
    build_docx(report, REPORT_DOCX)
    cleanup_case_databases()

    print(f"按计划执行测试：{total} 个")
    print(f"通过：{passed}，失败：{failed}，错误：{errors}，跳过：{skipped}")
    print(f"通过率：{report['summary']['pass_rate']:.2f}%")
    print(f"核心业务模块语句覆盖率：{report['summary']['coverage_percent']:.2f}%")
    print(f"Word 报告：{REPORT_DOCX}")
    print(f"Markdown 报告：{REPORT_MD}")
    print(f"JSON 结果：{REPORT_JSON}")
    print(f"JUnit XML：{REPORT_XML}")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
