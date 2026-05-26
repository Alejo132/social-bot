import anthropic
import json
import re
import os
from datetime import datetime, timedelta
import random
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

BEST_HOURS_INSTAGRAM = ["08:00", "12:00", "17:00", "19:00", "21:00"]
BEST_HOURS_LINKEDIN = ["08:00", "09:00", "12:00", "17:00", "18:00"]


def _build_prompt(negocio_info: dict, tema: str, plataforma: str, cantidad: int) -> str:
    nombre = negocio_info.get("nombre", "el negocio")
    industria = negocio_info.get("industria", "general")
    tono = negocio_info.get("tono", "casual")
    producto = negocio_info.get("producto_principal", "sus productos/servicios")

    tono_desc = {
        "formal": "profesional, serio y corporativo",
        "casual": "amigable, cercano y conversacional",
        "energetico": "entusiasta, dinámico y motivador",
    }.get(tono, "amigable y cercano")

    if plataforma == "instagram":
        platform_rules = (
            "- Cuerpo del post: MÁXIMO 150 caracteres (sin contar hashtags)\n"
            "- Los hashtags van SEPARADOS del cuerpo en el campo 'hashtags'\n"
            "- Usa emojis relevantes para mayor engagement\n"
            "- Tono visual y llamativo\n"
            "- Incluye un call-to-action breve"
        )
    else:  # linkedin
        platform_rules = (
            "- Cuerpo del post: MÁXIMO 300 caracteres\n"
            "- Tono profesional, agrega valor al lector\n"
            "- Máximo 3-5 hashtags relevantes (sin spam)\n"
            "- Puede incluir bullets o líneas separadas\n"
            "- Enfocado en insights, logros o conocimiento del sector"
        )

    prompt = f"""Eres un experto en marketing digital y redes sociales. Genera exactamente {cantidad} posts para {plataforma.upper()} para el siguiente negocio:

NEGOCIO: {nombre}
INDUSTRIA: {industria}
PRODUCTO PRINCIPAL: {producto}
TONO DE COMUNICACIÓN: {tono_desc}
TEMA DEL POST: {tema}

REGLAS PARA {plataforma.upper()}:
{platform_rules}

Responde ÚNICAMENTE con un JSON válido con este formato exacto (sin texto adicional antes o después):
{{
  "posts": [
    {{
      "contenido": "texto del post aquí (sin hashtags)",
      "hashtags": "#hashtag1 #hashtag2 #hashtag3",
      "imagen_sugerida": "descripción breve de la imagen o foto ideal para este post",
      "mejor_hora": "HH:MM"
    }}
  ]
}}

Genera exactamente {cantidad} posts variados y creativos sobre el tema: {tema}
Asegúrate de que cada post sea diferente y aporte valor único."""

    return prompt


def generar_posts(negocio_info: dict, tema: str, plataforma: str, cantidad: int) -> list[dict]:
    """
    Generate social media posts using Claude.

    Args:
        negocio_info: dict with keys: nombre, industria, tono, producto_principal
        tema: topic/theme for the posts
        plataforma: 'instagram' or 'linkedin'
        cantidad: number of posts to generate

    Returns:
        list of dicts with keys: contenido, hashtags, imagen_sugerida, mejor_hora
    """
    prompt = _build_prompt(negocio_info, tema, plataforma, cantidad)

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=2048,
        messages=[
            {
                "role": "user",
                "content": prompt,
            }
        ],
    )

    response_text = message.content[0].text.strip()

    # Strip markdown code blocks if present
    if response_text.startswith("```"):
        response_text = re.sub(r"^```(?:json)?\n?", "", response_text)
        response_text = re.sub(r"\n?```$", "", response_text)
        response_text = response_text.strip()

    data = json.loads(response_text)
    posts = data.get("posts", [])

    # Assign best posting hours if model didn't provide valid ones
    best_hours = BEST_HOURS_INSTAGRAM if plataforma == "instagram" else BEST_HOURS_LINKEDIN
    for i, post in enumerate(posts):
        if not post.get("mejor_hora") or not re.match(r"^\d{2}:\d{2}$", post.get("mejor_hora", "")):
            post["mejor_hora"] = best_hours[i % len(best_hours)]

    return posts[:cantidad]
