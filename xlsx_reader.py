import openpyxl


def read_reviews_from_xlsx(file_path: str) -> str:
    """
    Read WB reviews export xlsx file.
    WB exports reviews with columns like: date, rating, text, answer, etc.
    Returns all review texts joined as string.
    """
    wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    ws = wb.active

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return ""

    # Find header row and text column
    headers = [str(h).lower().strip() if h else "" for h in rows[0]]

    # WB review columns (try common names)
    text_col = None
    rating_col = None
    date_col = None

    for i, h in enumerate(headers):
        if any(k in h for k in ["текст", "отзыв", "комментарий", "text", "review", "comment"]):
            text_col = i
        if any(k in h for k in ["оценка", "рейтинг", "rating", "stars", "балл"]):
            rating_col = i
        if any(k in h for k in ["дата", "date"]):
            date_col = i

    # If no header found, try to find text by content (longest column)
    if text_col is None and len(rows) > 1:
        col_lengths = [0] * len(rows[0])
        for row in rows[1:6]:
            for i, cell in enumerate(row):
                if cell:
                    col_lengths[i] += len(str(cell))
        text_col = col_lengths.index(max(col_lengths))

    reviews = []
    for row in rows[1:]:
        if not row or not any(row):
            continue

        text = ""
        rating = ""
        date = ""

        if text_col is not None and text_col < len(row):
            text = str(row[text_col]).strip() if row[text_col] else ""
        if rating_col is not None and rating_col < len(row):
            rating = str(row[rating_col]).strip() if row[rating_col] else ""
        if date_col is not None and date_col < len(row):
            date = str(row[date_col]).strip() if row[date_col] else ""

        if not text or text == "None":
            continue

        review_line = ""
        if rating:
            review_line += f"Оценка: {rating}. "
        if date:
            review_line += f"Дата: {date}. "
        review_line += text

        reviews.append(review_line)

    wb.close()
    return "\n".join(reviews)
