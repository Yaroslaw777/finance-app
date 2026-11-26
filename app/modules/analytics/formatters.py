"""Форматери звітів (патерн Strategy): новий формат = новий клас."""
import csv
import io
from abc import ABC, abstractmethod


class ReportFormatter(ABC):
    """Інтерфейс IReportFormatter з діаграми класів ЛР3."""
    mimetype = ""
    extension = ""

    @abstractmethod
    def render(self, header, rows):
        """header: список колонок; rows: ітератор рядків (списків)."""


class CsvFormatter(ReportFormatter):
    mimetype, extension = "text/csv; charset=utf-8", "csv"

    def render(self, header, rows):
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=";")
        writer.writerow(header)
        for row in rows:                 # рядки читаються потоково (Iterator)
            writer.writerow(row)
        # BOM, щоб Excel коректно відкрив кирилицю (UTF-8)
        return ("\ufeff" + buf.getvalue()).encode("utf-8")


class PdfFormatter(ReportFormatter):
    mimetype, extension = "application/pdf", "pdf"
    FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

    def render(self, header, rows):
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
        from reportlab.lib import colors
        pdfmetrics.registerFont(TTFont("DejaVu", self.FONT))   # шрифт з кирилицею
        buf = io.BytesIO()
        data = [list(header)] + [list(r) for r in rows]
        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), "DejaVu"), ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)]))
        SimpleDocTemplate(buf, pagesize=landscape(A4)).build([table])
        return buf.getvalue()


FORMATTERS = {"csv": CsvFormatter(), "pdf": PdfFormatter()}
