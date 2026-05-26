#!/usr/bin/env python3
"""
Demo script: generates Instagram + LinkedIn posts for a sample restaurant.
Usage: python demo.py
"""

import os
from dotenv import load_dotenv
from generador import generar_posts

load_dotenv()

RESTAURANTE = {
    "nombre": "La Terraza del Mar",
    "industria": "restaurante / gastronomía",
    "tono": "casual",
    "producto_principal": "mariscos frescos y cocina mediterránea",
}

TEMA = "fin de semana especial: menú degustación con vista al mar"


def separator(char="─", width=60):
    print(char * width)


def print_post(post: dict, index: int, plataforma: str):
    separator()
    print(f"  POST #{index + 1} — {plataforma.upper()}")
    separator()
    print()
    print("📝 CONTENIDO:")
    print(f"   {post['contenido']}")
    print()
    if post.get("hashtags"):
        print("🏷️  HASHTAGS:")
        print(f"   {post['hashtags']}")
        print()
    if post.get("imagen_sugerida"):
        print("📷 IMAGEN SUGERIDA:")
        print(f"   {post['imagen_sugerida']}")
        print()
    print(f"🕐 MEJOR HORA PARA PUBLICAR: {post.get('mejor_hora','—')}")
    print()


def main():
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY no está configurada.")
        print("Copia .env.example a .env y agrega tu API key.")
        return

    print()
    print("=" * 60)
    print("  SOCIAL BOT — Demo de generación de contenido")
    print("=" * 60)
    print(f"  Negocio : {RESTAURANTE['nombre']}")
    print(f"  Industria: {RESTAURANTE['industria']}")
    print(f"  Tema    : {TEMA}")
    print("=" * 60)
    print()

    # --- Instagram ---
    print("▶ Generando 3 posts para INSTAGRAM...")
    ig_posts = generar_posts(RESTAURANTE, TEMA, "instagram", 3)
    print(f"  ✅ {len(ig_posts)} posts generados")
    print()

    for i, post in enumerate(ig_posts):
        print_post(post, i, "instagram")

    separator("═")
    print()

    # --- LinkedIn ---
    print("▶ Generando 3 posts para LINKEDIN...")
    li_posts = generar_posts(RESTAURANTE, TEMA, "linkedin", 3)
    print(f"  ✅ {len(li_posts)} posts generados")
    print()

    for i, post in enumerate(li_posts):
        print_post(post, i, "linkedin")

    separator("═")
    print()
    print("RESUMEN FINAL")
    separator()
    total = len(ig_posts) + len(li_posts)
    print(f"  Total posts generados : {total}")
    print(f"  Instagram             : {len(ig_posts)}")
    print(f"  LinkedIn              : {len(li_posts)}")
    print()
    print("TIP: Para ver el dashboard web, ejecuta:")
    print("  python app.py")
    print("  → http://localhost:5003")
    print()


if __name__ == "__main__":
    main()
