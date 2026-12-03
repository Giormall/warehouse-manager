"""
PDF Generator for Warehouse Manager
Creates installation sheets, customer history reports, and stock reports

Features:
âœ… Customer History Report (NEW!)
âœ… Installation Sheets
âœ… Stock Reports
âœ… Professional Warehouse Manager branding
âœ… Greek language support
âœ… Auto file naming
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Tuple
from collections import defaultdict
import sqlite3

# ============================================================================
# COLORS (App Theme)
# ============================================================================

COLORS = {
    "bg_primary": "#0a1929",
    "bg_secondary": "#132f4c",
    "accent": "#1a4d6f",
    "text_primary": "#0a1929",
    "text_secondary": "#666666",
    "border": "#b2bac2",
    "header_bg": "#132f4c",
    "row_alt": "#f5f5f5",
}


# ============================================================================
# PDF GENERATOR CLASS
# ============================================================================

class PDFGenerator:
    """Generate PDF reports for Warehouse Manager"""

    def __init__(self, db_path: str = "warehouse.db"):
        self.db_path = db_path
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self):
        """Setup custom paragraph styles"""
        # Title style
        self.title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=20,
            textColor=colors.HexColor(COLORS["text_primary"]),
            spaceAfter=12,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )

        # Subtitle style
        self.subtitle_style = ParagraphStyle(
            'CustomSubtitle',
            parent=self.styles['Heading2'],
            fontSize=16,
            textColor=colors.HexColor(COLORS["header_bg"]),
            spaceAfter=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )

        # Header style
        self.header_style = ParagraphStyle(
            'CustomHeader',
            parent=self.styles['Heading2'],
            fontSize=13,
            textColor=colors.HexColor(COLORS["header_bg"]),
            spaceAfter=8,
            spaceBefore=12,
            fontName='Helvetica-Bold'
        )

        # Body style
        self.body_style = ParagraphStyle(
            'CustomBody',
            parent=self.styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor(COLORS["text_primary"]),
            spaceAfter=6,
            fontName='Helvetica'
        )

        # Small text style
        self.small_style = ParagraphStyle(
            'CustomSmall',
            parent=self.styles['Normal'],
            fontSize=9,
            textColor=colors.HexColor(COLORS["text_secondary"]),
            spaceAfter=4,
            fontName='Helvetica'
        )

        # Footer style
        self.footer_style = ParagraphStyle(
            'Footer',
            parent=self.body_style,
            fontSize=8,
            textColor=colors.HexColor(COLORS["text_secondary"]),
            alignment=TA_CENTER
        )

    def _add_header(self, elements: list, report_title: str, report_subtitle: str,
                    report_id: str, customer_name: str = None, customer_code: str = None):
        """Add standard header to PDF"""
        # Logo - Warehouse Manager Shield
        logo_paths = [
            Path("assets/logo.png"),  # Production path
            Path("logo.png"),  # Development path
        ]

        logo_added = False
        for logo_path in logo_paths:
            if logo_path.exists():
                try:
                    # Create logo centered at top
                    logo = Image(str(logo_path), width=40 * mm, height=47 * mm, kind='proportional')

                    # Create table to center logo
                    logo_table = Table([[logo]], colWidths=[40 * mm])
                    logo_table.setStyle(TableStyle([
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ]))

                    elements.append(logo_table)
                    elements.append(Spacer(1, 5 * mm))
                    logo_added = True
                    break
                except Exception as e:
                    print(f"Could not load logo from {logo_path}: {e}")
                    continue

        if not logo_added:
            # Fallback if no logo found
            elements.append(Spacer(1, 10 * mm))

        # Company name
        company_title = Paragraph("MY COMPANY", self.title_style)
        elements.append(company_title)

        company_subtitle = Paragraph("Warehouse Management System", self.small_style)
        elements.append(company_subtitle)
        elements.append(Spacer(1, 8 * mm))

        # Divider
        divider = Paragraph("â•" * 80, self.small_style)
        elements.append(divider)
        elements.append(Spacer(1, 5 * mm))

        # Report title
        title = Paragraph(report_title, self.title_style)
        elements.append(title)

        # Report subtitle (Greek)
        subtitle = Paragraph(report_subtitle, self.subtitle_style)
        elements.append(subtitle)
        elements.append(Spacer(1, 5 * mm))

        # Report info table
        info_data = [
            [f"<b>Report ID:</b> {report_id}"],
            [f"<b>Generated:</b> {datetime.now().strftime('%d/%m/%Y %H:%M')}"]
        ]

        if customer_name:
            customer_info = f"{customer_name}"
            if customer_code:
                customer_info += f" ({customer_code})"
            info_data.append([f"<b>Customer:</b> {customer_info}"])

        for row in info_data:
            para = Paragraph(row[0], self.body_style)
            elements.append(para)

        elements.append(Spacer(1, 5 * mm))

        # Bottom divider
        divider2 = Paragraph("â•" * 80, self.small_style)
        elements.append(divider2)
        elements.append(Spacer(1, 8 * mm))

    def _add_footer(self, elements: list):
        """Add standard footer to PDF"""
        elements.append(Spacer(1, 10 * mm))

        footer_line = Paragraph("_" * 80, self.small_style)
        elements.append(footer_line)
        elements.append(Spacer(1, 3 * mm))

        footer_text = f"<b>My Company</b> - Warehouse Management System v1.0<br/>" + \
                      f"Generated: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
        footer = Paragraph(footer_text, self.footer_style)
        elements.append(footer)

    def create_customer_history_report(
            self,
            customer_id: int,
            output_path: Path,
            include_status: List[str] = None,
            date_from: str = None,
            date_to: str = None
    ) -> bool:
        """
        Create Customer History Report PDF

        Args:
            customer_id: Customer ID
            output_path: Path where to save the PDF
            include_status: List of statuses to include (default: all)
            date_from: Start date filter (YYYY-MM-DD)
            date_to: End date filter (YYYY-MM-DD)

        Returns:
            True if successful, False otherwise
        """
        try:
            # Get customer data
            customer = self._get_customer(customer_id)
            if not customer:
                print(f"Customer {customer_id} not found")
                return False

            # Get serials data
            serials_data = self._get_customer_serials(
                customer_id,
                include_status=include_status,
                date_from=date_from,
                date_to=date_to
            )

            if not serials_data:
                print(f"No serials found for customer {customer_id}")
                return False

            # Generate report ID
            report_id = f"CH-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}"

            # Create PDF document
            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=A4,
                rightMargin=20 * mm,
                leftMargin=20 * mm,
                topMargin=20 * mm,
                bottomMargin=20 * mm
            )

            # Container for PDF elements
            elements = []

            # Add header
            self._add_header(
                elements,
                report_title="CUSTOMER HISTORY REPORT",
                report_subtitle="Î™Î£Î¤ÎŸÎ¡Î™ÎšÎŸ Î Î•Î›Î‘Î¤Î— - Î•ÎžÎŸÎ Î›Î™Î£ÎœÎŸÎ£",
                report_id=report_id,
                customer_name=customer['name'],
                customer_code=customer['code']
            )

            # Customer Information Section
            self._add_customer_info_section(elements, customer)

            # Equipment Section (Grouped by Product Category)
            self._add_equipment_section(elements, serials_data)

            # Add footer
            self._add_footer(elements)

            # Build PDF
            doc.build(elements)
            print(f"âœ… PDF created: {output_path}")
            return True

        except Exception as e:
            print(f"Error creating customer history PDF: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _get_customer(self, customer_id: int) -> Optional[Dict]:
        """Get customer data from database"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute('''
                SELECT id, code, name, address, phone, email, notes
                FROM customers
                WHERE id = ?
            ''', (customer_id,))

            row = cursor.fetchone()
            conn.close()

            if row:
                return dict(row)
            return None

        except Exception as e:
            print(f"Error getting customer: {e}")
            return None

    def _get_customer_serials(
            self,
            customer_id: int,
            include_status: List[str] = None,
            date_from: str = None,
            date_to: str = None
    ) -> List[Dict]:
        """Get customer serials with filters"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            # Build query
            query = '''
                SELECT 
                    s.serial_number,
                    s.status,
                    s.installation_date,
                    s.location,
                    s.notes,
                    p.name as product_name,
                    p.brand,
                    p.model,
                    p.category
                FROM serials s
                LEFT JOIN products p ON s.product_id = p.id
                WHERE s.customer_id = ?
            '''

            params = [customer_id]

            # Add status filter
            if include_status:
                placeholders = ','.join('?' * len(include_status))
                query += f' AND s.status IN ({placeholders})'
                params.extend(include_status)

            # Add date filters
            if date_from:
                query += ' AND s.installation_date >= ?'
                params.append(date_from)

            if date_to:
                query += ' AND s.installation_date <= ?'
                params.append(date_to)

            query += ' ORDER BY p.category, s.installation_date DESC'

            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()

            return [dict(row) for row in rows]

        except Exception as e:
            print(f"Error getting customer serials: {e}")
            return []

    def _add_customer_info_section(self, elements: list, customer: Dict):
        """Add customer information section"""
        # Section header
        header = Paragraph("CUSTOMER INFORMATION", self.header_style)
        elements.append(header)
        elements.append(Spacer(1, 3 * mm))

        # Customer info table
        customer_data = [
            ["Code:", customer.get('code', 'N/A')],
            ["Name:", customer.get('name', 'N/A')],
            ["Address:", customer.get('address', 'N/A')],
            ["Phone:", customer.get('phone', 'N/A')],
            ["Email:", customer.get('email', 'N/A')],
        ]

        customer_table = Table(customer_data, colWidths=[40 * mm, 130 * mm])
        customer_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e8eef4')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor(COLORS["text_primary"])),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor(COLORS["border"])),
        ]))
        elements.append(customer_table)
        elements.append(Spacer(1, 10 * mm))

    def _add_equipment_section(self, elements: list, serials_data: List[Dict]):
        """Add equipment section grouped by product category"""
        # Section header
        header = Paragraph("INSTALLED EQUIPMENT / Î•Î“ÎšÎ‘Î¤Î•Î£Î¤Î—ÎœÎ•ÎÎŸÎ£ Î•ÎžÎŸÎ Î›Î™Î£ÎœÎŸÎ£", self.header_style)
        elements.append(header)
        elements.append(Spacer(1, 5 * mm))

        # Group serials by category
        grouped = defaultdict(list)
        for serial in serials_data:
            category = serial.get('category') or serial.get('product_name', 'Other')
            grouped[category].append(serial)

        # Add each category group
        for category, category_serials in sorted(grouped.items()):
            # Category header
            category_header = Paragraph(
                f"<b>{category.upper()}</b> ({len(category_serials)} items)",
                self.body_style
            )
            elements.append(category_header)
            elements.append(Spacer(1, 2 * mm))

            # Equipment table
            equipment_data = [
                ["Serial #", "Product", "Brand", "Model", "Status", "Install Date", "Location"]
            ]

            for serial in category_serials:
                equipment_data.append([
                    serial.get('serial_number', 'N/A'),
                    serial.get('product_name', 'N/A'),
                    serial.get('brand', 'N/A'),
                    serial.get('model', 'N/A'),
                    serial.get('status', 'N/A'),
                    serial.get('installation_date', 'N/A') or 'N/A',
                    serial.get('location', 'N/A') or '-'
                ])

            equipment_table = Table(
                equipment_data,
                colWidths=[28 * mm, 28 * mm, 22 * mm, 22 * mm, 22 * mm, 22 * mm, 26 * mm]
            )
            equipment_table.setStyle(TableStyle([
                # Header row
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(COLORS["header_bg"])),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 9),
                # Data rows
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                ('TOPPADDING', (0, 0), (-1, -1), 5),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor(COLORS["border"])),
                # Alternating row colors
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor(COLORS["row_alt"])]),
            ]))
            elements.append(equipment_table)
            elements.append(Spacer(1, 7 * mm))

    # ========================================================================
    # EXISTING METHODS (Keep for compatibility)
    # ========================================================================

    def create_installation_sheet(
            self,
            customer_id: int,
            serials: List[Tuple],  # List of (serial_id, product_id, supplier_id)
            output_path: Path,
            technician: str = ""
    ) -> bool:
        """
        Create an installation sheet PDF (LEGACY - kept for compatibility)

        Args:
            customer_id: Customer ID
            serials: List of tuples (serial_id, product_id, supplier_id)
            output_path: Path where to save the PDF
            technician: Name of the technician (optional)

        Returns:
            True if successful, False otherwise
        """
        try:
            # Get customer
            customer = self._get_customer(customer_id)
            if not customer:
                return False

            # Get serials data (convert from tuples)
            serial_ids = [s[0] if isinstance(s, tuple) else s for s in serials]
            serials_data = self._get_serials_by_ids(serial_ids)

            # Generate report
            return self.create_customer_history_report(
                customer_id=customer_id,
                output_path=output_path
            )

        except Exception as e:
            print(f"Error creating installation sheet: {e}")
            return False

    def _get_serials_by_ids(self, serial_ids: List[int]) -> List[Dict]:
        """Get serials by their IDs"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            placeholders = ','.join('?' * len(serial_ids))
            cursor.execute(f'''
                SELECT 
                    s.serial_number,
                    s.status,
                    s.installation_date,
                    s.location,
                    p.name as product_name,
                    p.brand,
                    p.model,
                    p.category
                FROM serials s
                LEFT JOIN products p ON s.product_id = p.id
                WHERE s.id IN ({placeholders})
            ''', serial_ids)

            rows = cursor.fetchall()
            conn.close()

            return [dict(row) for row in rows]

        except Exception as e:
            print(f"Error getting serials: {e}")
            return []

    def create_stock_report(
            self,
            products_data: List[dict],
            output_path: Path
    ) -> bool:
        """
        Create a stock report PDF (LEGACY - kept for compatibility)

        Args:
            products_data: List of product dictionaries with stock info
            output_path: Path where to save the PDF

        Returns:
            True if successful, False otherwise
        """
        try:
            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=A4,
                rightMargin=20 * mm,
                leftMargin=20 * mm,
                topMargin=20 * mm,
                bottomMargin=20 * mm
            )

            elements = []

            # Header
            self._add_header(
                elements,
                report_title="STOCK REPORT",
                report_subtitle="Î‘ÎÎ‘Î¦ÎŸÎ¡Î‘ Î‘Î ÎŸÎ˜Î•ÎœÎ‘Î¤ÎŸÎ£",
                report_id=f"SR-{datetime.now().strftime('%Y%m%d-%H%M')}"
            )

            # Stock table
            stock_data = [
                ["Product", "Brand", "Model", "Available", "Assigned", "Faulty", "Total"]
            ]

            for item in products_data:
                stock_data.append([
                    item.get('name', 'N/A'),
                    item.get('brand', 'N/A'),
                    item.get('model', 'N/A'),
                    str(item.get('available', 0)),
                    str(item.get('assigned', 0)),
                    str(item.get('faulty', 0)),
                    str(item.get('total', 0))
                ])

            stock_table = Table(stock_data, colWidths=[45 * mm, 25 * mm, 25 * mm, 20 * mm, 25 * mm, 20 * mm, 20 * mm])
            stock_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(COLORS["header_bg"])),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 9),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor(COLORS["border"])),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor(COLORS["row_alt"])]),
            ]))
            elements.append(stock_table)

            # Footer
            self._add_footer(elements)

            # Build PDF
            doc.build(elements)
            return True

        except Exception as e:
            print(f"Error creating stock report: {e}")
            return False


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def generate_customer_history_filename(customer_code: str) -> str:
    """
    Generate filename for customer history report

    Args:
        customer_code: Customer code

    Returns:
        Filename string
    """
    timestamp = datetime.now().strftime('%Y%m%d_%H%M')
    return f"customer_history_{customer_code}_{timestamp}.pdf"


def get_exports_dir() -> Path:
    """Get exports directory path, create if doesn't exist"""
    exports_dir = Path("exports")
    exports_dir.mkdir(exist_ok=True)
    return exports_dir