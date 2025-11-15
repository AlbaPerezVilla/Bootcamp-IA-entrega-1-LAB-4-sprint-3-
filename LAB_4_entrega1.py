## Sprint 3 lab 4 entrega 1

import sys
print(sys.executable)

## Importaciones
import json
from typing import List, Optional
from datetime import datetime
import openai
from pydantic import BaseModel, Field, field_validator
from openai import OpenAI

openai.api_key="sk-YOUR_FAKE_API_KEY"

## Definición de los schemas usando pydantic
# - ProductSEO: contiene la información principal del producto y datos optimizados para SEO
# - GeneratorMeta: metadatos sobre la generación
# - ProductSEOResponse: container que agrupa productos y meta

class ProductSEO(BaseModel):
    product_id: str = Field(..., description="Identificador interno del producto")
    name: str = Field(..., description="Nombre del producto")
    short_description: str = Field(..., description="Descripción corta (1-2 frases)")
    long_description: str = Field(..., description="Descripción larga optimizada para SEO")
    seo_keywords: List[str] = Field(..., description="Lista de palabras clave para SEO")
    seo_score: Optional[float] = Field(None, ge=0.0, le=100.0, description="Puntuación SEO estimada 0-100")


    @field_validator('seo_keywords')
    def keywords_not_empty(cls, v):
        if not v:
            raise ValueError('seo_keywords no puede estar vacío')
        return v

class GeneratorMeta(BaseModel):
    generated_at: datetime
    model: str
    prompt_hash: Optional[str] = None

class ProductSEOResponse(BaseModel):
    products: List[ProductSEO]
    meta: GeneratorMeta

## Función para construir el prompt que obliga al modelo a devolver JSON
# Puntos clave:
# - Pedir estrictamente JSON (nada más que JSON)
# - Dar el esquema esperado (campos y tipos)
# - Incluir ejemplos (opcional) y límites (p. ej. longitud de texto)

def build_prompt_for_product(product_name: str, product_id: str, example_style: Optional[str] = None) -> str:
    base = f"Genera un objeto JSON que describa un producto con datos optimizados para SEO.\n"
    base += "La salida debe ser **únicamente** un JSON válido (sin texto adicional).\n"
    base += "El JSON debe ajustarse al siguiente esquema:\n"
    base += json.dumps({
        "product_id": "string",
        "name": "string",
        "short_description": "string (1-2 frases)",
        "long_description": "string (250-500 palabras, optimizada para SEO)",
        "seo_keywords": ["string"],
        "seo_score": "number (0-100, opcional)"
    }, indent=2, ensure_ascii=False)
    base += "\nGenera también un contenedor con metadatos: generated_at (ISO 8601), model (nombre del modelo).\n"
    base += f"Producto a describir: nombre='{product_name}', id='{product_id}'.\n"
    if example_style:
        base += "Estilo de ejemplo: " + example_style + "\n"
    base += "Asegúrate de que el JSON esté bien formado. Nada fuera del JSON.\n"
    base += "Ejemplo de salida esperada (solo para mostrar estructura, no lo copies literalmente):\n"
    base += '{\n "products": [ { "product_id": "p1", "name": "...", "short_description": "...", "long_description": "...", "seo_keywords": ["..."], "seo_score": 85 } ],\n "meta": { "generated_at": "2025-01-01T12:00:00Z", "model": "gpt-x" }\n}\n'
    return base

## Función que realiza la petición a la API de OpenAI
from openai import OpenAI

client = OpenAI(api_key=openai.api_key)

def call_openai_for_structured_json(prompt: str, model: str = "gpt-4o-mini") -> str:
    """
    Llama a OpenAI usando la interfaz v2.8 y devuelve el contenido de la respuesta.
    """
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "Eres un generador estricto de JSON."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.0,
        max_tokens=800
    )
    return resp.choices[0].message.content

## Validación de la respuesta con pydantic
def validate_and_parse_response(raw_text: str) -> ProductSEOResponse:
    """Intenta parsear un texto (presumiblemente JSON) y validarlo contra ProductSEOResponse."""
    try:
        # A veces los modelos incluyen texto extra; extraemos el primer bloque JSON.
        # Intento simple: buscar el primer '{' y el último '}' para recortar.
        start = raw_text.find('{')
        end = raw_text.rfind('}')
        if start == -1 or end == -1:
            raise ValueError('No se encontró JSON en la respuesta')
        json_text = raw_text[start:end+1]
        parsed = json.loads(json_text)
        validated = ProductSEOResponse.parse_obj(parsed)
        return validated
    except (json.JSONDecodeError, ValueError) as e:
        # Re-raise con contexto para manejo en el caller
        raise RuntimeError(f"Validación o parseo fallido: {e}")
    
## Caso de uso práctico: generación de descripción SEO para un wearable (reloj inteligente ficticio).
if __name__ == '__main__':
    productos = [
    {"name": "Aurora Smartwatch X100", "id": "aurora-x100"},
    {"name": "EcoBreeze Air Purifier 3000", "id": "ecobreeze-3000"},
    {"name": "ZenBook Pro Laptop 15\"", "id": "zenbookpro-15"},
]

for p in productos:
    prompt = build_prompt_for_product(p["name"], p["id"], example_style="Tono profesional, orientado a ecommerce y SEO.")
    # --- Primero intentamos llamar a la API real ---
    try:
        raw_response = call_openai_for_structured_json(prompt, model="gpt-4o-mini")
        validated_response = validate_and_parse_response(raw_response)
        print(f"\n=== Resultado validado (API real) para {p['name']} ===")
        print(validated_response.json(indent=2, ensure_ascii=False))

    except Exception as e:
        print(f"\n No se pudo generar con API real para {p['name']}: {e}")
        print("Usando simulación...")

        # --- Bloque simulado como fallback ---
        simulated = {
            "products": [
                {
                    "product_id": p["id"],
                    "name": p["name"],
                    "short_description": f"Descripción breve de {p['name']}.",
                    "long_description": f"Descripción larga optimizada para SEO de {p['name']} incluyendo palabras clave y detalles importantes para ecommerce...",
                    "seo_keywords": ["producto", "ejemplo", p["name"]],
                    "seo_score": 90.0
                }
            ],
            "meta": {
                "generated_at": datetime.utcnow().isoformat() + 'Z',
                "model": "simulated-model-v1"
            }
        }
        validated_simulated = validate_and_parse_response(json.dumps(simulated, ensure_ascii=False))
        print(validated_simulated.json(indent=2, ensure_ascii=False))
