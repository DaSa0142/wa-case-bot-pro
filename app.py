"""
WhatsApp Case Intake Bot (Spanish) – FastAPI MVP
------------------------------------------------
Flujo:
1) El bot guía al usuario por campos del evento (formulario conversacional).
2) Guarda el progreso por usuario (en memoria; en producción: Redis/DB).
3) Comando REPORTE genera PDF con Extracto de Evento + Detalle y devuelve enlace.
4) Comando REINICIAR borra el caso en curso.
5) Comando AYUDA muestra comandos.

Requisitos:
- Python 3.10+
- pip install -r requirements.txt

Variables de entorno:
- VERIFY_TOKEN (para verificación del webhook)
- WHATSAPP_TOKEN (Bearer token de WhatsApp Cloud API)
- PHONE_NUMBER_ID (ID del número en WhatsApp Cloud)
- BASE_PUBLIC_URL (URL pública donde corre este servicio; ej. https://mi-bot.com)

Ejecutar local:
- uvicorn app:app --host 0.0.0.0 --port 8000
- Exponga con ngrok y use la URL pública en BASE_PUBLIC_URL y en el Webhook de Meta.
"""
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import PlainTextResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Dict, List, Optional
from datetime import datetime
import os
import uuid
import requests
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from dotenv import load_dotenv

load_dotenv()

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "test-verify")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID", "")
BASE_PUBLIC_URL = os.getenv("BASE_PUBLIC_URL", "http://localhost:8000")

app = FastAPI(title="WhatsApp Case Intake Bot")

# Archivos servidos (PDFs creados)
FILES_DIR = os.path.join(os.getcwd(), "files")
os.makedirs(FILES_DIR, exist_ok=True)
app.mount("/files", StaticFiles(directory=FILES_DIR), name="files")

# Estado en memoria (usar Redis/DB en prod)
class CaseData(BaseModel):
    created_at: datetime
    step_index: int = 0
    data: Dict[str, str] = {}

sessions: Dict[str, CaseData] = {}

# Definición de campos conversacionales
FORM_STEPS: List[Dict[str, str]] = [
    {"key": "fecha_hora", "q": "📅 Indica FECHA y HORA del evento (ej: 07/09/2025 21:00)"},
    {"key": "lugar", "q": "📍 LUGAR del hecho (calle, barrio, referencia)"},
    {"key": "zona", "q": "🧭 ZONA/SUBZONA/DISTRITO/CIRCUITO/SUBCIRCUITO (si aplica)"},
    {"key": "coordenadas", "q": "🗺️ COORDENADAS (lat, lon) si las tienes"},
    {"key": "espacio_area", "q": "🏙️ ESPACIO (público/privado) y ÁREA (urbano/rural)"},
    {"key": "cronologia", "q": "🕓 Breve CRONOLOGÍA de los hechos (qué ocurrió)"},
    {"key": "victimas_heridos", "q": "🧑‍🤝‍🧑 Nº de VÍCTIMAS y HERIDOS (edad/sexo si se conoce)"},
    {"key": "indicios", "q": "🧪 INDICIOS levantados (vainas, balas, etc.)"},
    {"key": "armas", "q": "🔫 TIPO DE ARMA involucrada (si se conoce)"},
    {"key": "gdo", "q": "🧩 Posible GDO/grupo involucrado o conflicto (si aplica)"},
    {"key": "hipotesis", "q": "💡 HIPÓTESIS preliminar (móvil/causa probable)"},
    {"key": "observaciones", "q": "📝 OBSERVACIONES adicionales (patrón, modus operandi, etc.)"},
]

HELP_TEXT = (
    "🤖 *Comandos*\n"
    "- *REPORTE*: genera PDF con extracto y detalle.\n"
    "- *REINICIAR*: borra el caso en curso y comienza de nuevo.\n"
    "- *AYUDA*: muestra esta ayuda.\n"
    "Escribe *OMITIR* para saltar un campo.\n"
)

WELCOME = (
    "Hola, soy el *Bot de Registro de Casos*. Te guiaré por un breve formulario.\n"
    "Cuando terminemos, envía *REPORTE* para generar el PDF.\n\n"
    f"{HELP_TEXT}"
)

# WhatsApp Cloud API
WHATSAPP_URL = f"https://graph.facebook.com/v20.0/{PHONE_NUMBER_ID}/messages"
HEADERS = {"Authorization": f"Bearer {WHATSAPP_TOKEN}", "Content-Type": "application/json"}

def wa_send_text(to: str, body: str):
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": body},
    }
    try:
        r = requests.post(WHATSAPP_URL, headers=HEADERS, json=payload, timeout=15)
        r.raise_for_status()
    except Exception as e:
        print("WA send error:", e)

# PDF
def build_pdf(case: CaseData, phone: str) -> str:
    case_id = str(uuid.uuid4())
    pdf_path = os.path.join(FILES_DIR, f"reporte_{phone}_{case_id}.pdf")

    doc = SimpleDocTemplate(
        pdf_path, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm,
        topMargin=1.5*cm, bottomMargin=1.5*cm
    )
    styles = getSampleStyleSheet()
    elements = []

    title = f"REPORTE DE EVENTO – {case.created_at.strftime('%Y-%m-%d %H:%M')}"
    elements.append(Paragraph(title, styles['Title']))
    elements.append(Spacer(1, 12))

    extracto_fields = [
        ("Fecha/Hora", case.data.get("fecha_hora", "-")),
        ("Lugar", case.data.get("lugar", "-")),
        ("Zona/Dist.", case.data.get("zona", "-")),
        ("Coordenadas", case.data.get("coordenadas", "-")),
        ("Espacio/Área", case.data.get("espacio_area", "-")),
        ("Víctimas/Heridos", case.data.get("victimas_heridos", "-")),
        ("Armas", case.data.get("armas", "-")),
        ("Posible GDO", case.data.get("gdo", "-")),
        ("Hipótesis", case.data.get("hipotesis", "-")),
    ]

    table_data = [["Campo", "Valor"]] + extracto_fields
    table = Table(table_data, colWidths=[5*cm, 10*cm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.black),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    elements.append(Paragraph("EXTRACTO DE EVENTO", styles['Heading2']))
    elements.append(table)
    elements.append(Spacer(1, 12))

    def add_section(title: str, key: str):
        elements.append(Paragraph(title, styles['Heading2']))
        text = case.data.get(key, "-")
        elements.append(Paragraph(text.replace('\n', '<br/>'), styles['BodyText']))
        elements.append(Spacer(1, 8))

    add_section("CRONOLOGÍA", "cronologia")
    add_section("INDICIOS", "indicios")
    add_section("OBSERVACIONES", "observaciones")

    elements.append(Spacer(1, 12))
    elements.append(Paragraph(f"Generado por Bot – {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}", styles['Italic']))

    doc.build(elements)
    return pdf_path

def get_or_create_session(phone: str) -> CaseData:
    if phone not in sessions:
        sessions[phone] = CaseData(created_at=datetime.utcnow(), step_index=0, data={})
    return sessions[phone]

def next_question(case: CaseData) -> Optional[str]:
    if case.step_index < len(FORM_STEPS):
        return FORM_STEPS[case.step_index]["q"]
    return None

def set_answer_and_advance(case: CaseData, text: str):
    key = FORM_STEPS[case.step_index]["key"]
    if text.strip().upper() != "OMITIR":
        case.data[key] = text.strip()
    else:
        case.data[key] = "(omitido)"
    case.step_index += 1

@app.get("/webhook", response_class=PlainTextResponse)
async def verify(request: Request):
    params = dict(request.query_params)
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")
    if mode == "subscribe" and token == VERIFY_TOKEN:
        return PlainTextResponse(content=challenge)
    raise HTTPException(status_code=403, detail="Verification failed")

@app.post("/webhook")
async def incoming(request: Request):
    payload = await request.json()
    try:
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                messages = value.get("messages", [])
                if not messages:
                    continue
                for msg in messages:
                    if msg.get("type") != "text":
                        from_ = msg["from"]
                        wa_send_text(from_, "Por ahora solo acepto texto. Escribe AYUDA o envía información del caso.")
                        continue

                    text = msg["text"]["body"].strip()
                    from_ = msg["from"]

                    up = text.upper()
                    if up == "AYUDA":
                        wa_send_text(from_, HELP_TEXT)
                        continue
                    if up == "REINICIAR":
                        sessions.pop(from_, None)
                        wa_send_text(from_, "Caso reiniciado. Empecemos de nuevo.\n" + WELCOME)
                        wa_send_text(from_, FORM_STEPS[0]["q"])
                        continue
                    if up == "REPORTE":
                        case = sessions.get(from_)
                        if not case or not case.data:
                            wa_send_text(from_, "No tengo datos para generar el reporte. Empecemos:\n" + WELCOME)
                            wa_send_text(from_, FORM_STEPS[0]["q"])
                            continue
                        pdf_path = build_pdf(case, from_)
                        file_name = os.path.basename(pdf_path)
                        public_url = f"{BASE_PUBLIC_URL}/files/{file_name}"
                        wa_send_text(from_, f"📄 Reporte generado: {public_url}")
                        continue

                    case = get_or_create_session(from_)
                    if case.step_index == 0 and not case.data:
                        wa_send_text(from_, WELCOME)

                    if case.step_index < len(FORM_STEPS):
                        set_answer_and_advance(case, text)
                        q = next_question(case)
                        if q:
                            wa_send_text(from_, q)
                        else:
                            wa_send_text(from_, "✅ ¡Formulario completo! Escribe *REPORTE* para generar el PDF o *REINICIAR* para empezar de nuevo.")
                    else:
                        wa_send_text(from_, "Ya completaste todos los campos. Escribe *REPORTE* para generar el PDF o *REINICIAR*.")

        return JSONResponse({"status": "ok"})
    except Exception as e:
        print("Webhook error:", e)
        return JSONResponse({"status": "error", "detail": str(e)}, status_code=500)

@app.get("/health", response_class=PlainTextResponse)
async def health():
    return "ok"
