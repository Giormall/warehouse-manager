"""
╔══════════════════════════════════════════════════════════════════════════════╗
║              QUOTATION PDF GENERATOR - PROFESSIONAL FORMAT                   ║
║                    Warehouse Manager - v2.0.0                        ║
╚══════════════════════════════════════════════════════════════════════════════╝

Creates professional quotation PDFs matching company format:
- My Company header with company info
- Customer details section with Υπόψη, Θέμα, Κάλυψη, Απαιτήσεις
- Product table with images: ΑΠΕΙΚΟΝΙΣΗ | ΠΕΡΙΓΡΑΦΗ | ΤΙΜΗ ΜΟΝΑΔΟΣ | ΤΕΜ | ΣΥΝΟΛΟ
- Greek language support
- Page numbers

AUTHOR: Georgios Mallousis
DATE: November 2024
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm, cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
    Image, PageBreak, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
import sqlite3
import json
import os


# ============================================================================
# FONT SETUP - VERDANA WITH FALLBACK TO HELVETICA
# ============================================================================

def setup_arial_greek():
    """
    Load Arial font with FULL Unicode/Greek support
    Arial is installed by default on Windows

    Returns:
        tuple: (font_name, font_bold_name)
    """
    try:
        import os
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        # Windows fonts directory
        windows_fonts = os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts')

        # Arial paths
        arial_normal = os.path.join(windows_fonts, 'arial.ttf')
        arial_bold = os.path.join(windows_fonts, 'arialbd.ttf')

        # Register Arial with Unicode support
        if os.path.exists(arial_normal) and os.path.exists(arial_bold):
            pdfmetrics.registerFont(TTFont('Arial-Unicode', arial_normal))
            pdfmetrics.registerFont(TTFont('Arial-Unicode-Bold', arial_bold))
            print("[OK] Arial loaded - Greek characters supported")
            return ('Arial-Unicode', 'Arial-Unicode-Bold')
        else:
            print("[ERROR] Arial.ttf not found!")
            print(f"   Expected path: {arial_normal}")
            return ('Helvetica', 'Helvetica-Bold')

    except Exception as e:
        print(f"[ERROR] Font loading error: {e}")
        import traceback
        traceback.print_exc()
        return ('Helvetica', 'Helvetica-Bold')


# Load Arial for all text
FONT_NORMAL, FONT_BOLD = setup_arial_greek()

# ============================================================================
# CONSTANTS
# ============================================================================

# Company details printed on every quotation. Fill these in for your business.
COMPANY_NAME = "MY COMPANY"
COMPANY_SUBTITLE = "Your slogan here"
COMPANY_LEGAL = "Α.Φ.Μ: 000000000 – ΔΟΥ: — – Γ.Ε.ΜΗ: —"
COMPANY_LICENSE = "Αρ. Αδείας: —"
COMPANY_CERT1 = "Αρ. Πιστοποίησης: —"
COMPANY_CERT2 = ""
COMPANY_CERT3 = ""
COMPANY_ADDRESS = "Οδός 1, Πόλη"
COMPANY_PHONE = "210 0000000"
COMPANY_EMAIL = "info@example.com"
COMPANY_WEB = "www.example.com"
COMPANY_CITY = "Αθήνα"

HEADER_BLUE = colors.HexColor("#0288d1")
TABLE_HEADER_BLUE = colors.HexColor("#0288d1")
TEXT_BLACK = colors.HexColor("#000000")
TEXT_GRAY = colors.HexColor("#666666")
BORDER_GRAY = colors.HexColor("#cccccc")
ALT_ROW = colors.HexColor("#f5f9fc")


# ============================================================================
# HELPER FUNCTIONS FOR SAFE FLOAT CONVERSION
# ============================================================================

def safe_float(value, default=0.0):
    """
    Safely convert value to float, handling None and strings

    Args:
        value: Value to convert (can be None, int, float, or string)
        default: Default value if conversion fails

    Returns:
        float: Converted value or default
    """
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def format_price(value, default=''):
    """
    Format price with 2 decimals, handling None and strings

    Args:
        value: Price value to format
        default: Default string if value is None or invalid

    Returns:
        str: Formatted price or default
    """
    if value is None:
        return default
    float_val = safe_float(value, None)
    if float_val is None:
        return default
    return f"{float_val:.2f} €"


# ============================================================================
# PDF GENERATOR CLASS
# ============================================================================

class QuotationPDFGenerator:
    """Generate professional quotation PDFs"""

    def __init__(self, db_path: str = "warehouse.db"):
        self.db_path = db_path
        self.styles = getSampleStyleSheet()
        self._setup_styles()

    def _setup_styles(self):
        """Setup custom paragraph styles"""
        self.company_info_style = ParagraphStyle(
            'CompanyInfo', parent=self.styles['Normal'], fontSize=7,
            textColor=TEXT_GRAY, alignment=TA_LEFT, fontName=FONT_NORMAL, leading=9
        )
        self.section_style = ParagraphStyle(
            'SectionHeader', parent=self.styles['Normal'], fontSize=10,
            textColor=TEXT_BLACK, fontName=FONT_BOLD, spaceAfter=2
        )
        self.normal_style = ParagraphStyle(
            'NormalText', parent=self.styles['Normal'], fontSize=9,
            textColor=TEXT_BLACK, fontName=FONT_NORMAL, leading=12
        )
        self.cell_style = ParagraphStyle(
            'TableCell', parent=self.styles['Normal'], fontSize=8,
            textColor=TEXT_BLACK, fontName=FONT_NORMAL, leading=10
        )
        self.header_style = ParagraphStyle(
            'TableHeader', parent=self.styles['Normal'], fontSize=9,
            textColor=colors.white, fontName=FONT_BOLD, alignment=TA_CENTER
        )

    def _get_quotation_data(self, quotation_id: int) -> Optional[Dict]:
        """Get quotation data from database"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                cursor.execute("""
                    SELECT q.*, c.address as customer_address, c.phone as customer_phone
                    FROM quotations q
                    LEFT JOIN customers c ON q.customer_id = c.id
                    WHERE q.id = ?
                """, (quotation_id,))

                row = cursor.fetchone()
                if not row:
                    return None

                quotation = dict(row)

                cursor.execute("""
                    SELECT * FROM quotation_items WHERE quotation_id = ? ORDER BY sort_order
                """, (quotation_id,))

                items = [dict(item) for item in cursor.fetchall()]
                quotation['items'] = items

                return quotation
        except Exception as e:
            print(f"Error getting quotation data: {e}")
            return None

    def _create_header(self, quotation: Dict) -> List:
        """Create document header with company info"""
        elements = []

        # Try to find logo
        logo_paths = [
            Path("assets/logo.png"),
            Path("logo.png"),
            Path("icon.png"),
        ]

        logo = None
        for logo_path in logo_paths:
            if logo_path.exists():
                try:
                    logo = Image(str(logo_path), width=30 * mm, height=35 * mm)
                    break
                except:
                    continue

        company_info = f"""
        <b>{COMPANY_NAME}</b><br/>
        <font size="8" color="#0288d1"><b>{COMPANY_SUBTITLE}</b></font><br/><br/>
        <font size="7" color="#666666">
        {COMPANY_LEGAL}<br/>
        {COMPANY_LICENSE}<br/>
        {COMPANY_CERT1}<br/>
        {COMPANY_CERT2}<br/>
        {COMPANY_CERT3}
        </font>
        """

        contact_info = f"""
        <font size="8" color="#666666">
        <b>{COMPANY_ADDRESS}</b><br/>
        {COMPANY_PHONE}<br/>
        <font color="#0288d1">{COMPANY_EMAIL}</font><br/>
        <font color="#0288d1">{COMPANY_WEB}</font>
        </font>
        """

        if logo:
            header_data = [[logo, Paragraph(company_info, self.company_info_style),
                            Paragraph(contact_info, self.company_info_style)]]
            header_table = Table(header_data, colWidths=[35 * mm, 90 * mm, 55 * mm])
        else:
            header_data = [
                [Paragraph(company_info, self.company_info_style), Paragraph(contact_info, self.company_info_style)]]
            header_table = Table(header_data, colWidths=[120 * mm, 60 * mm])

        header_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('ALIGN', (0, 0), (0, 0), 'LEFT'),
            ('ALIGN', (-1, 0), (-1, 0), 'RIGHT'),
        ]))

        elements.append(header_table)
        elements.append(Spacer(1, 8 * mm))

        line = Table([['']] * 1, colWidths=[180 * mm])
        line.setStyle(TableStyle([('LINEABOVE', (0, 0), (-1, 0), 1, HEADER_BLUE)]))
        elements.append(line)
        elements.append(Spacer(1, 5 * mm))

        return elements

    def _create_customer_section(self, quotation: Dict) -> List:
        """Create customer info section"""
        elements = []

        customer_name = quotation.get('customer_name', '')
        customer_address = quotation.get('customer_address', '') or ''
        attention_to = quotation.get('attention_to', '') or ''
        subject = quotation.get('subject', '') or ''
        coverage = quotation.get('coverage', '') or ''
        requirements = quotation.get('requirements', '') or ''
        quote_number = quotation.get('quote_number', '')

        date_str = quotation.get('date', '')
        try:
            date_formatted = datetime.fromisoformat(date_str).strftime('%d/%m/%Y')
        except:
            date_formatted = date_str

        left_content = f"""
        <b>Προς:</b> {customer_name}<br/>
        <b>Διεύθυνση:</b> {customer_address}<br/>
        <b>Υπόψη:</b> {attention_to}<br/>
        <b>Θέμα:</b> {subject}<br/>
        <b>Κάλυψη:</b> {coverage}<br/>
        <b>Απαιτήσεις συστήματος:</b> {requirements}
        """

        right_content = f"""
        <b>Αριθμός πρωτοκόλλου:</b> {quote_number}<br/>
        <b>{COMPANY_CITY}:</b> {date_formatted}
        """

        info_data = [[Paragraph(left_content, self.normal_style), Paragraph(right_content, self.normal_style)]]
        info_table = Table(info_data, colWidths=[120 * mm, 60 * mm])
        info_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('ALIGN', (0, 0), (0, 0), 'LEFT'),
            ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
        ]))

        elements.append(info_table)
        elements.append(Spacer(1, 8 * mm))

        return elements

    def _create_products_table(self, items: List[Dict], hide_prices: bool = False) -> Table:
        """Create products table with images"""
        # Headers - conditional based on hide_prices
        if hide_prices:
            headers = [
                Paragraph('<b>ΑΠΕΙΚΟΝΙΣΗ</b>', self.header_style),
                Paragraph('<b>ΠΕΡΙΓΡΑΦΗ</b>', self.header_style),
                Paragraph('<b>ΤΕΜ</b>', self.header_style),
            ]
        else:
            headers = [
                Paragraph('<b>ΑΠΕΙΚΟΝΙΣΗ</b>', self.header_style),
                Paragraph('<b>ΠΕΡΙΓΡΑΦΗ</b>', self.header_style),
                Paragraph('<b>ΤΙΜΗ<br/>ΜΟΝΑΔΟΣ</b>', self.header_style),
                Paragraph('<b>ΤΕΜ</b>', self.header_style),
                Paragraph('<b>ΣΥΝΟΛΟ</b>', self.header_style),
            ]

        table_data = [headers]

        for item in items:
            # Image cell
            image_cell = ''
            image_path = item.get('image_path', '')

            if image_path:
                paths_to_try = [
                    Path(image_path),
                    Path("assets/images/products") / Path(image_path).name,
                    Path("assets/images/products") / image_path,
                ]

                for img_path in paths_to_try:
                    if img_path.exists():
                        try:
                            image_cell = Image(str(img_path), width=25 * mm, height=25 * mm)
                            break
                        except:
                            continue

            # Description
            product_code = item.get('product_code', '')
            product_name = item.get('product_name', '')
            description = item.get('description', '')
            desc_text = f"<b>{product_name} - {product_code}</b><br/><br/>{description}"
            desc_cell = Paragraph(desc_text, self.cell_style)

            quantity = item.get('quantity', 1)
            qty_cell = str(quantity)

            # Build row based on hide_prices
            if hide_prices:
                table_data.append([image_cell, desc_cell, qty_cell])
            else:
                # Prices
                unit_price = item.get('unit_price')
                price_cell = format_price(unit_price, '')

                line_total = item.get('line_total')
                total_cell = format_price(line_total, '')

                table_data.append([image_cell, desc_cell, price_cell, qty_cell, total_cell])

        # Column widths based on hide_prices
        if hide_prices:
            col_widths = [30 * mm, 130 * mm, 20 * mm]
        else:
            col_widths = [30 * mm, 95 * mm, 25 * mm, 15 * mm, 25 * mm]

        table = Table(table_data, colWidths=col_widths, repeatRows=1)

        # Base styling
        style_commands = [
            ('BACKGROUND', (0, 0), (-1, 0), TABLE_HEADER_BLUE),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), FONT_BOLD),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('TOPPADDING', (0, 0), (-1, 0), 8),
            ('FONTNAME', (0, 1), (-1, -1), FONT_NORMAL),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('VALIGN', (0, 1), (-1, -1), 'TOP'),
            ('ALIGN', (0, 1), (0, -1), 'CENTER'),  # Image column
            ('ALIGN', (1, 1), (1, -1), 'LEFT'),  # Description column
            ('GRID', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 1), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
        ]

        # Column-specific alignment based on hide_prices
        if hide_prices:
            # 3 columns: Image, Description, Quantity
            style_commands.append(('ALIGN', (2, 1), (2, -1), 'CENTER'))  # Quantity
        else:
            # 5 columns: Image, Description, Unit Price, Quantity, Total
            style_commands.append(('ALIGN', (2, 1), (2, -1), 'CENTER'))  # Unit Price
            style_commands.append(('ALIGN', (3, 1), (3, -1), 'CENTER'))  # Quantity
            style_commands.append(('ALIGN', (4, 1), (4, -1), 'CENTER'))  # Total

        # Alternating row colors
        for i in range(2, len(table_data), 2):
            style_commands.append(('BACKGROUND', (0, i), (-1, i), ALT_ROW))

        table.setStyle(TableStyle(style_commands))
        return table

    def _create_footer(self, quotation: Dict, hide_prices: bool = False) -> List:
        """Create document footer with totals"""
        elements = []
        elements.append(Spacer(1, 10 * mm))

        # Show total only if not hiding prices
        if not hide_prices:
            total_amount = quotation.get('total_amount')
            if total_amount is not None:
                total_float = safe_float(total_amount)
                total_text = f"<b>ΓΕΝΙΚΟ ΣΥΝΟΛΟ: {total_float:.2f} €</b>"
                total_para = Paragraph(total_text, ParagraphStyle(
                    'Total', parent=self.styles['Normal'], fontSize=12,
                    textColor=TEXT_BLACK, fontName=FONT_BOLD, alignment=TA_RIGHT
                ))
                elements.append(total_para)
                elements.append(Spacer(1, 5 * mm))

        notes = quotation.get('notes', '')
        if notes:
            elements.append(Spacer(1, 5 * mm))
            elements.append(Paragraph("<b>ΣΗΜΕΙΩΣΕΙΣ:</b>", self.section_style))
            elements.append(Paragraph(notes, self.normal_style))

        elements.append(Spacer(1, 15 * mm))
        line = Table([['']] * 1, colWidths=[180 * mm])
        line.setStyle(TableStyle([('LINEABOVE', (0, 0), (-1, 0), 0.5, BORDER_GRAY)]))
        elements.append(line)

        footer_text = f"""
        <font size="8" color="#666666">
        <b>My Company</b> - Warehouse Management System<br/>
        Δημιουργήθηκε: {datetime.now().strftime('%d/%m/%Y %H:%M')}
        </font>
        """
        footer = Paragraph(footer_text, ParagraphStyle(
            'Footer', parent=self.styles['Normal'], fontSize=8,
            textColor=TEXT_GRAY, alignment=TA_CENTER, fontName=FONT_NORMAL
        ))
        elements.append(footer)

        return elements

    def _add_page_number(self, canvas, doc):
        """Add page number to each page"""
        canvas.saveState()
        canvas.setFont(FONT_NORMAL, 8)
        canvas.setFillColor(TEXT_GRAY)
        text = f"- {canvas.getPageNumber()} -"
        canvas.drawCentredString(A4[0] / 2, 15 * mm, text)
        canvas.restoreState()

    def create_quotation_pdf(self, quotation_id: int, output_path, hide_prices: bool = False) -> bool:
        """Create quotation PDF"""
        try:
            quotation = self._get_quotation_data(quotation_id)
            if not quotation:
                print(f"Quotation {quotation_id} not found")
                return False

            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            doc = SimpleDocTemplate(
                str(output_path), pagesize=A4,
                rightMargin=15 * mm, leftMargin=15 * mm,
                topMargin=15 * mm, bottomMargin=25 * mm
            )

            elements = []
            elements.extend(self._create_header(quotation))
            elements.extend(self._create_customer_section(quotation))

            items = quotation.get('items', [])
            if items:
                elements.append(self._create_products_table(items, hide_prices))

            elements.extend(self._create_footer(quotation, hide_prices))

            doc.build(elements, onFirstPage=self._add_page_number, onLaterPages=self._add_page_number)

            print(f"[OK] Quotation PDF created: {output_path}")
            return True

        except Exception as e:
            print(f"[X] Error creating quotation PDF: {e}")
            import traceback
            traceback.print_exc()
            return False


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def get_quotations_dir() -> Path:
    """Get/create quotations export directory"""
    exports_dir = Path("exports/quotations")
    exports_dir.mkdir(parents=True, exist_ok=True)
    return exports_dir


def generate_quotation_filename(quote_number: str) -> str:
    """Generate quotation PDF filename"""
    clean_number = quote_number.replace('/', '-').replace('\\', '-').replace("'", "")
    return f"Προσφορά_{clean_number}.pdf"


if __name__ == "__main__":
    generator = QuotationPDFGenerator()
    output_path = get_quotations_dir() / "test_quotation.pdf"
    success = generator.create_quotation_pdf(1, output_path)
    print(f"{'[OK]' if success else '[X]'} Test PDF {'created' if success else 'failed'}: {output_path}")