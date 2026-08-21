import pandas as pd
import io
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

import time

def format_dynamic_time(article):
    """Dynamically compute relative time string (e.g. 5 mins ago, 12 mins ago)."""
    ts = article.get("sort_time_ms") or article.get("fetch_time_ms")
    if ts and isinstance(ts, (int, float)) and ts > 0:
        now_ms = int(time.time() * 1000)
        diff_sec = max(0, int((now_ms - ts) / 1000))
        diff_min = int(diff_sec / 60)

        if diff_min < 1:
            return "अवघ्या काही सेकंदांपूर्वी (Just now)"
        elif diff_min < 60:
            return f"{diff_min} मिनिटांपूर्वी ({diff_min} mins ago)"
        else:
            diff_hr = int(diff_min / 60)
            return f"{diff_hr} तासांपूर्वी ({diff_hr} hr ago)"

    return article.get("published", "आज")

def prepare_articles_dataframe(articles):
    """Convert list of article dictionaries into a clean Pandas DataFrame."""
    data = []
    for idx, art in enumerate(articles, 1):
        data.append({
            "क्र. (Sr. No.)": idx,
            "न्यूज शीर्षक (Title)": art.get("title", ""),
            "न्यूज चॅनेल (Publisher)": art.get("source", "न्यूज"),
            "प्रकाशन वेळ (Time)": format_dynamic_time(art),
            "बातमीची लिंक (News Link)": art.get("url", ""),
            "थंबनेल इमेज लिंक (Image Link)": art.get("image", ""),
            "वर्ग (Category)": art.get("category", "राजकारण")
        })
    return pd.DataFrame(data)

def generate_excel_bytes(articles):
    """Generate professional formatted Excel (.xlsx) file in BytesIO."""
    df = prepare_articles_dataframe(articles)
    
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Today_Marathi_Politics')
        
        workbook = writer.book
        worksheet = writer.sheets['Today_Marathi_Politics']
        
        # Header formatting
        header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        
        thin_border = Border(
            left=Side(style='thin', color='CBD5E1'),
            right=Side(style='thin', color='CBD5E1'),
            top=Side(style='thin', color='CBD5E1'),
            bottom=Side(style='thin', color='CBD5E1')
        )
        
        for col_num, col_name in enumerate(df.columns, 1):
            cell = worksheet.cell(row=1, column=col_num)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            
        # Format data rows
        for row_idx in range(2, len(df) + 2):
            for col_idx in range(1, len(df.columns) + 1):
                cell = worksheet.cell(row=row_idx, column=col_idx)
                cell.border = thin_border
                cell.alignment = Alignment(vertical="center")
                
                # Make links clickable
                val = str(cell.value or '')
                if val.startswith("http"):
                    cell.hyperlink = val
                    cell.font = Font(color="0284C7", underline="single")

        # Auto-adjust column widths
        for col in worksheet.columns:
            max_len = max(len(str(cell.value or '')) for cell in col)
            col_letter = openpyxl.utils.get_column_letter(col[0].column)
            worksheet.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 65)

    return output.getvalue()

def generate_csv_bytes(articles):
    """Generate UTF-8-BOM CSV bytes so Marathi text opens cleanly in Excel."""
    df = prepare_articles_dataframe(articles)
    csv_str = df.to_csv(index=False, encoding='utf-8-sig')
    return csv_str.encode('utf-8-sig')
