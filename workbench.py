"""Local desktop workbench for the synthetic Agentic SchemaLens MCP case. Requires PySide6."""

import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from PySide6.QtCore import QRect, QRectF, QSize, Qt, QUrl
    from PySide6.QtGui import (
        QColor, QDesktopServices, QFont, QIntValidator, QPainter, QPalette, QPen,
        QSyntaxHighlighter, QTextCharFormat,
    )
    from PySide6.QtWidgets import (
        QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
        QListWidgetItem, QPlainTextEdit, QPushButton, QStyle, QStyledItemDelegate,
        QTabWidget, QVBoxLayout, QWidget,
    )
except ImportError as error:
    raise SystemExit("Install the desktop dependency with: python -m pip install PySide6") from error


from typography import install_font

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixture.sql"


STYLE = """
QWidget {
    background:#000; color:#ededed; font-family:'Liberation Mono'; font-size:15px;
    selection-background-color:#e8e8e8; selection-color:#090909;
}
QLabel {background:transparent; border:0;}
QFrame#top {background:#121212; border:1px solid #656565; border-radius:13px;}
QLabel#brand {font-size:19px; font-weight:bold;}
QLabel#mark {background:#ededed; color:#080808; border-radius:5px; font-size:16px; font-weight:bold;}
QLabel#mode {background:#080808; color:#c9c9c9; border:1px solid #474747;
             border-radius:9px; padding:4px 11px; font-size:13px;}
QLabel#lead {font-size:14px; color:#bcbcbc;}
QLabel#title {font-size:29px; font-weight:bold; color:#f4f4f4;}
QLabel#panelTitle {font-size:19px; font-weight:bold; color:#f4f4f4;}
QLabel#fieldTitle {font-size:16px; font-weight:bold; color:#ededed;}
QLabel#hint {font-size:14px; color:#bdbdbd;}
QLabel#status {background:#191919; border:1px solid #515151; border-radius:8px;
               padding:4px 9px; font-size:13px; color:#dbdbdb;}
QFrame#rule {background:#393939; min-height:1px; max-height:1px; border:none;}
QPushButton {background:#202020; color:#f2f2f2; border:1px solid #777;
             border-bottom:3px solid #525252; border-radius:9px; min-height:30px;
             padding:3px 10px; font-size:15px; font-weight:bold;}
QPushButton:hover {background:#363636; border-color:#c6c6c6; border-bottom-color:#8c8c8c;}
QPushButton:pressed {background:#454545; border:2px solid #eee;}
QPushButton:focus {border:2px solid #eee; padding:2px 9px;}
QPushButton[primary="true"] {background:#e8e8e8; color:#090909; border:1px solid #f5f5f5;
                             border-bottom:3px solid #9c9c9c;}
QPushButton[primary="true"]:hover {background:white;}
QPushButton[primary="true"]:focus {border:2px solid white;}
QPushButton#openReport {font-weight:normal; font-size:13px; min-height:21px;
                        border-radius:7px; border-bottom-width:2px; padding:2px 9px;}
QPushButton:disabled {color:#898989; border-color:#3e3e3e; background:#151515;}
QLineEdit {background:#070707; border:1px solid #909090; border-radius:8px;
           font-size:18px; padding:5px 9px;}
QLineEdit:focus {border:2px solid #e7e7e7; padding:4px 8px;}
QListWidget {background:#101010; border:0; outline:0; padding:0;}
QTabWidget {background:transparent;}
QTabWidget::pane {background:#0b0b0b; border:1px solid #555; border-radius:9px;
                  top:0; margin-top:5px; padding:3px;}
QTabBar {background:transparent; border:0;}
QTabBar::tab {background:#151515; color:#c4c4c4; min-height:23px; padding:2px 12px;
              margin-right:6px; border:1px solid #484848; border-radius:7px; font-size:14px;}
QTabBar::tab:selected {background:#e3e3e3; color:#080808; border-color:#e3e3e3; font-weight:bold;}
QTabBar::tab:hover:!selected {color:#fff; background:#2d2d2d; border-color:#939393;}
QPlainTextEdit {background:#0b0b0b; border:0; border-radius:7px; padding:7px 9px;
                font-size:16px; color:#e9e9e9;}
QScrollBar:vertical {background:#161616; width:9px; margin:0; border-radius:4px;}
QScrollBar:horizontal {background:#161616; height:9px; margin:0; border-radius:4px;}
QScrollBar::handle {background:#686868; min-width:18px; min-height:18px; border-radius:4px;}
QScrollBar::handle:hover {background:#aaa;}
QScrollBar::add-line, QScrollBar::sub-line {width:0;height:0;}
QScrollBar::add-page, QScrollBar::sub-page {background:transparent;}
QToolTip {background:#eee; color:#000; border:1px solid #777; border-radius:4px; padding:4px;}
"""


def column_rects(rect):
    """Shared grid for the header, selectable relationships and keyboard focus."""
    bounds = [0, .22, .49, .75, 1]
    regions = []
    for start, end in zip(bounds, bounds[1:]):
        x = round(rect.width() * start)
        width = round(rect.width() * end) - x
        regions.append(QRect(rect.x() + x + 10, rect.y(), width - 20, rect.height()))
    return regions


def draw_columns(painter, rect, cells):
    left = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
    right = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight
    for i, (value, bounds) in enumerate(zip(cells, column_rects(rect))):
        text = painter.fontMetrics().elidedText(value, Qt.TextElideMode.ElideRight, bounds.width())
        painter.drawText(bounds, right if i == 3 else left, text)


class RelationHeader(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(29)
        self.setAccessibleName("Status, source field, target key, matched populated references")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#262626"))
        painter.drawRoundedRect(self.rect().adjusted(0, 1, -1, -1), 7, 7)
        font = QFont("Liberation Mono")
        font.setPixelSize(13)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#c9c9c9"))
        draw_columns(painter, self.rect(), ["STATUS", "SOURCE FIELD", "TARGET KEY", "MATCHED"])


class RelationDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(0, 32)

    def paint(self, painter, option, index):
        cells = index.data(Qt.ItemDataRole.UserRole)
        if not cells:
            return
        painter.save()
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(option.rect, QColor("#101010"))
        if selected or hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#e7e7e7" if selected else "#292929"))
            painter.drawRoundedRect(option.rect.adjusted(1, 1, -1, -1), 7, 7)
        font = QFont("Liberation Mono")
        font.setPixelSize(16)
        font.setBold(selected)
        painter.setFont(font)
        painter.setPen(QColor("#080808" if selected else "#e6e6e6"))
        draw_columns(painter, option.rect, cells)
        painter.restore()


class EvidenceHighlighter(QSyntaxHighlighter):
    """Use typographic weight and luminance to distinguish headings and SQL verbs."""

    def __init__(self, document):
        super().__init__(document)
        self.strong = QTextCharFormat()
        self.strong.setFontWeight(QFont.Weight.Bold)
        self.strong.setForeground(QColor("#ffffff"))
        self.path_heading = QTextCharFormat(self.strong)
        self.path_heading.setFontPointSize(16)
        self.secondary = QTextCharFormat()
        self.secondary.setForeground(QColor("#bdbdbd"))

    def highlightBlock(self, text):
        if not text:
            return
        if text == "Diagnosis → Encounter → Patient":
            self.setFormat(0, len(text), self.path_heading)
        elif text.startswith("Run baseline"):
            self.setFormat(0, len("Run baseline"), self.strong)
        elif " → " in text or text.startswith(("Matched", "PASS", "OK")):
            self.setFormat(0, len(text), self.strong)
        elif text.startswith(("--", "Candidate", "Declared")):
            self.setFormat(0, len(text), self.secondary)
        for match in re.finditer(r"\b(?:SELECT|WHERE|LEFT JOIN|ORDER BY|FROM|ON|AS|AND|LIMIT|DISTINCT|PRAGMA)\b", text):
            self.setFormat(match.start(), len(match.group()), self.strong)


def label(text, name, wrap=False):
    item = QLabel(text)
    item.setObjectName(name)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setWordWrap(wrap)
    return item


def button(text, name, handler):
    item = QPushButton(text)
    item.setObjectName(name)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    item.clicked.connect(handler)
    return item


class ConsolePanel(QFrame):
    """Draw the raised edge and inset lip shared by the three work areas."""

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        outer = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setBrush(QColor("#101010"))
        painter.setPen(QPen(QColor("#818181"), 2))
        painter.drawRoundedRect(outer, 16, 16)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#303030"), 1))
        painter.drawRoundedRect(outer.adjusted(3, 3, -3, -3), 13, 13)


def panel(name):
    frame = ConsolePanel()
    frame.setObjectName(name)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(14, 12, 14, 13)
    layout.setSpacing(6)
    return frame, layout


def rule():
    item = QFrame()
    item.setObjectName("rule")
    item.setFixedHeight(1)
    return item


def output_box(name):
    item = QPlainTextEdit()
    item.setObjectName(name)
    item.setReadOnly(True)
    item.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    return item


def baseline_reference():
    db = sqlite3.connect(":memory:")
    try:
        db.executescript(FIXTURE.read_text(encoding="utf-8"))
        return db.execute("SELECT REF_A FROM DX03 WHERE DX_ID = 30").fetchone()[0]
    finally:
        db.close()


class Workbench(QWidget):
    """Desktop entry point; all controls operate on the shipped CLI and fixture."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Agentic SchemaLens MCP · Local workbench")
        self.setMinimumSize(1040, 670)
        self.resize(1440, 820)
        family = install_font()
        app = QApplication.instance()
        app.setFont(QFont(family, 11))
        # Neutral selection and focus colors also cover native child controls.
        palette = app.palette()
        for role, color in (
            (QPalette.ColorRole.Highlight, "#dedede"), (QPalette.ColorRole.HighlightedText, "#000000"),
            (QPalette.ColorRole.Base, "#000000"), (QPalette.ColorRole.Window, "#000000"),
            (QPalette.ColorRole.WindowText, "#eeeeee"), (QPalette.ColorRole.Text, "#eeeeee"),
            (QPalette.ColorRole.Button, "#171717"), (QPalette.ColorRole.ButtonText, "#eeeeee"),
            (QPalette.ColorRole.Link, "#eeeeee"),
        ):
            palette.setColor(role, QColor(color))
        self.setPalette(palette)
        self.setStyleSheet(STYLE)
        self.baseline = baseline_reference()
        self.relations = []
        self.session = tempfile.TemporaryDirectory(prefix="schemalens-workbench-")
        self.report_path = None
        self.build_ui()

    def build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 10, 18, 12)
        layout.setSpacing(0)
        top = QFrame()
        top.setObjectName("top")
        header = QHBoxLayout(top)
        header.setContentsMargins(13, 6, 11, 6)
        header.setSpacing(11)
        mark = label(">_", "mark")
        mark.setFixedSize(29, 22)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(mark)
        header.addWidget(label("Agentic SchemaLens MCP", "brand"))
        header.addStretch()
        header.addWidget(label("SQLite  /  synthetic fixture  /  local", "mode"))
        layout.addWidget(top)

        body = QVBoxLayout()
        body.setContentsMargins(0, 11, 0, 0)
        body.setSpacing(3)
        body.addWidget(label("Which diagnoses belong to an encounter?", "title"))
        body.addWidget(label("Inspect the joins, change one reference and compare the evidence.", "lead"))
        body.addSpacing(7)
        cols = QHBoxLayout()
        cols.setSpacing(12)
        body.addLayout(cols, 1)
        layout.addLayout(body, 1)

        controls, left = panel("controls")
        controls.setFixedWidth(273)
        cols.addWidget(controls, 0, Qt.AlignmentFlag.AlignTop)
        left.addWidget(label("Fixture controls", "panelTitle"))
        left.addWidget(label("Analyze the original hospital fixture.", "hint", True))
        self.baseline_button = button("Run baseline", "runBaseline", self.run_baseline)
        self.baseline_button.setProperty("primary", True)
        left.addWidget(self.baseline_button)
        left.addSpacing(2)
        left.addWidget(rule())
        left.addSpacing(2)
        left.addWidget(label("Edit a reference", "fieldTitle"))
        left.addWidget(label("DX03.REF_A  /  row 30", "hint"))
        self.fixture_value = QLineEdit(str(self.baseline))
        self.fixture_value.setObjectName("fixtureValue")
        self.fixture_value.setAccessibleName("Reference A for diagnosis row 30")
        self.fixture_value.setValidator(QIntValidator(0, 2147483647, self))
        self.fixture_value.returnPressed.connect(self.run_edited)
        left.addWidget(self.fixture_value)
        left.addWidget(label("Try encounter 1008 in a temporary copy.", "hint", True))
        left.addWidget(button("Run edited fixture", "runEdited", self.run_edited))
        left.addSpacing(2)
        left.addWidget(rule())
        left.addSpacing(2)
        left.addWidget(label("Verification", "fieldTitle"))
        left.addWidget(label("Run the regression suite and inspect its output.", "hint", True))
        left.addWidget(button("Run tests", "runTests", self.run_tests))

        workspace = QWidget()
        workspace.setObjectName("workspace")
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(10)
        cols.addWidget(workspace, 1)

        relationships, right = panel("relationsCard")
        right.setSpacing(0)
        workspace_layout.addWidget(relationships)
        heading = QHBoxLayout()
        heading.addWidget(label("Relationships", "panelTitle"))
        heading.addStretch()
        self.status = label("Ready to run", "status")
        self.status.setAccessibleName("Execution status")
        heading.addWidget(self.status)
        right.addLayout(heading)
        right.addSpacing(6)
        right.addWidget(RelationHeader())
        self.relation_list = QListWidget()
        self.relation_list.setObjectName("relationList")
        self.relation_list.setAccessibleName("Relationships, status and matched non-null rows")
        self.relation_list.setMouseTracking(True)
        self.relation_list.setItemDelegate(RelationDelegate(self.relation_list))
        self.relation_list.setFixedHeight(96)
        self.relation_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.relation_list.currentRowChanged.connect(self.inspect_relation)
        self.relation_list.itemClicked.connect(lambda _item: self.inspect_relation(self.relation_list.currentRow()))
        right.addWidget(self.relation_list)
        evidence, evidence_layout = panel("evidenceCard")
        workspace_layout.addWidget(evidence, 1)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("evidenceTabs")
        self.summary = output_box("summaryEvidence")
        self.summary.setPlainText(
            "Path to investigate\n"
            "Diagnosis → Encounter → Patient\n\n"
            "Encounter    A hospital visit.\n"
            "Diagnosis    A finding recorded for a visit.\n\n"
            "Run baseline to test which fields connect these records."
        )
        self.sql = output_box("sqlEvidence")
        self.sql.setPlainText("Run baseline to inspect the executed SQL and unmatched values.")
        self.run_output = output_box("runOutput")
        self.run_output.setPlainText("Command output will appear after a run.")
        self.highlighters = [EvidenceHighlighter(box.document()) for box in (self.summary, self.sql, self.run_output)]
        self.tabs.addTab(self.summary, "Summary")
        self.tabs.addTab(self.sql, "SQL evidence")
        self.tabs.addTab(self.run_output, "Run output")
        self.open_report_button = button("Open HTML report", "openReport", self.open_report)
        self.open_report_button.setEnabled(False)
        self.open_report_button.setToolTip("View this run’s report in your browser while the workbench is open.")
        self.tabs.setCornerWidget(self.open_report_button)
        evidence_layout.addWidget(self.tabs, 1)

    @staticmethod
    def execute(args):
        environment = os.environ.copy()
        environment["PYTHONIOENCODING"] = "utf-8"
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, *args], cwd=ROOT, env=environment,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
            errors="replace", timeout=45, check=False,
        )

    def fail(self, message):
        self.status.setText("Run did not complete.")
        self.run_output.setPlainText(message)
        self.tabs.setCurrentWidget(self.run_output)

    def run_baseline(self):
        self.fixture_value.setText(str(self.baseline))
        self.run_case(None)

    def run_edited(self):
        value, parsed = self.fixture_value.validator().locale().toInt(self.fixture_value.text())
        if not parsed or not self.fixture_value.hasAcceptableInput():
            self.fail("Enter a non-negative integer reference, then run the edited fixture.")
            return
        self.run_case(value)

    def run_case(self, value):
        self.relation_list.clear()
        self.relations = []
        self.sql.clear()
        self.summary.clear()
        self.report_path = None
        self.open_report_button.setEnabled(False)
        run_name = "Baseline" if value is None else "Edited fixture"
        try:
            dest = Path(tempfile.mkdtemp(prefix="run-", dir=self.session.name))
            args = ["demo.py", "--out", str(dest)]
            if value is not None:
                fixture = dest / "edited.sql"
                fixture.write_text(
                    FIXTURE.read_text(encoding="utf-8")
                    + f"\nUPDATE DX03 SET REF_A = {value} WHERE DX_ID = 30;\n",
                    encoding="utf-8",
                )
                args.extend(["--fixture", str(fixture)])
            result = self.execute(args)
            if result.returncode:
                self.fail(result.stdout)
                return
            evidence = json.loads((dest / "evidence.json").read_text(encoding="utf-8"))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            self.fail(str(error))
            return
        self.report_path = dest / "report.html"
        self.open_report_button.setEnabled(True)
        self.run_output.setPlainText(result.stdout.rstrip() + "\n\nThe HTML and JSON files are available until you close this workbench.")
        self.relations = sorted(evidence["relations"], key=lambda r: (r["status"] != "declared", r["source"]))
        for row in self.relations:
            state = "Declared" if row["status"] == "declared" else "Candidate"
            cells = [state, row["source"], row["target"], f"{row['matched']} / {row['checked']}"]
            item = QListWidgetItem("   ".join(cells))
            item.setData(Qt.ItemDataRole.UserRole, cells)
            self.relation_list.addItem(item)
        self.baseline_button.setProperty("primary", False)
        self.baseline_button.style().unpolish(self.baseline_button)
        self.baseline_button.style().polish(self.baseline_button)
        self.status.setText(
            f"{run_name} complete   ·   {len(evidence['tables'])} tables   ·   {len(evidence['trace'])} SQL steps"
        )
        if self.relations:
            self.relation_list.setCurrentRow(0)
        else:
            self.sql.setPlainText("No relationships were found in this run.")
            self.tabs.setCurrentWidget(self.sql)

    def inspect_relation(self, index):
        if index < 0 or index >= len(self.relations):
            return
        row = self.relations[index]
        unmatched = ", ".join(str(value) for value in row["orphans"]) or "none observed"
        notes = ["-- Match coverage", row["sql"]]
        if row.get("metadata_sql"):
            notes.extend(["", "-- Schema declaration", row["metadata_sql"]])
        notes.extend(["", "-- Unmatched sample", row["orphan_sql"]])
        state = (
            "Declared foreign key in the schema." if row["status"] == "declared"
            else "Candidate join. Source-owner review required."
        )
        self.summary.setPlainText(
            f"{row['source']} → {row['target']}\n{state}\n\n"
            f"Matched references      {row['matched']} / {row['checked']}\n"
            f"Unmatched references    {row['unmatched']}\n"
            f"Null references         {row['nulls']}\n\n"
            f"Unmatched example keys  {unmatched}\n\n"
            "A match means the reference exists in the target table."
        )
        self.sql.setPlainText("\n".join(notes))
        self.tabs.setCurrentWidget(self.summary)

    def open_report(self):
        if self.report_path is None:
            return
        if not self.report_path.is_file():
            self.fail(f"The report file is no longer available. Run the fixture again.\n{self.report_path}")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.report_path))):
            self.fail(f"Open this report in a browser while the workbench is running.\n{self.report_path}")

    def closeEvent(self, event):
        self.open_report_button.setEnabled(False)
        self.report_path = None
        self.session.cleanup()
        super().closeEvent(event)

    def run_tests(self):
        try:
            result = self.execute(["-m", "unittest", "-v", "test_demo"])
        except (OSError, subprocess.SubprocessError) as error:
            self.fail(str(error))
            return
        self.run_output.setPlainText("python -m unittest -v test_demo\n\n" + result.stdout.rstrip())
        self.status.setText("Regression tests passed." if result.returncode == 0 else "Regression tests failed.")
        self.tabs.setCurrentWidget(self.run_output)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Agentic SchemaLens MCP")
    window = Workbench()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
