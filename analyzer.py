import os
import base64
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

SYSTEM_PROMPT = """Ты эксперт по маркетплейсу Wildberries. Анализируешь карточки конкурентов.

Тебе дают:
- Скрины слайдов карточки конкурента
- Отзывы покупателей на этот товар

Твоя задача — выдать структурированный анализ:

1. ЧТО ХОРОШО У КОНКУРЕНТА (из слайдов)
Что они показывают, какие характеристики выделяют, как подают товар

2. ЧТО ПЛОХО У КОНКУРЕНТА (из слайдов)
Чего не хватает, что сделано плохо, что можно улучшить

3. ЧТО ХОТЯТ ПОКУПАТЕЛИ (из отзывов)
Что хвалят, на что жалуются, какие характеристики важны

4. ЧТО ДОБАВИТЬ В СВОЮ КАРТОЧКУ
Конкретный список — какие слайды сделать, какие характеристики показать, какие боли закрыть

5. ГЛАВНЫЕ ИНСАЙТЫ
3-5 ключевых вывода которые дадут максимальный эффект

Пиши конкретно, без воды. Только обычный текст без HTML тегов."""


def smart_sample_reviews(reviews: str, max_chars: int = 12000) -> str:
    """Take most informative reviews — longest ones first."""
    lines = [r.strip() for r in reviews.split("\n") if r.strip()]
    meaningful = [r for r in lines if len(r) > 30]
    if not meaningful:
        return reviews[:max_chars]

    meaningful.sort(key=len, reverse=True)

    result = []
    total = 0
    for review in meaningful:
        if total + len(review) + 1 > max_chars:
            break
        result.append(review)
        total += len(review) + 1

    header = f"[Показано {len(result)} из {len(lines)} отзывов — самые подробные]\n\n"
    return header + "\n".join(result)


def analyze_competitor(photos: list, reviews: str) -> str:
    """Analyze competitor card photos and reviews using GPT-4o vision."""

    messages_content = []

    if photos:
        messages_content.append({
            "type": "text",
            "text": f"Вот {len(photos)} слайдов карточки конкурента на WB:"
        })
        for photo_bytes in photos:
            b64 = base64.b64encode(photo_bytes).decode("utf-8")
            messages_content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{b64}",
                    "detail": "high"
                }
            })

    if reviews:
        sampled = smart_sample_reviews(reviews, max_chars=12000)
        messages_content.append({
            "type": "text",
            "text": f"Отзывы покупателей:\n\n{sampled}"
        })

    if not messages_content:
        return "Нет материалов для анализа."

    messages_content.append({
        "type": "text",
        "text": "Сделай полный анализ по структуре из инструкции."
    })

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": messages_content}
        ],
        temperature=0.3,
        max_tokens=3000
    )

    return response.choices[0].message.content.strip()
