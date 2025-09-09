# WhatsApp Case Intake Bot (Español) – Principiantes

Este proyecto es un bot **sencillo** para recibir información de **casos** por WhatsApp y generar un **PDF** con el *Extracto de Evento* + detalle.

## 0) Requisitos
- Una cuenta de **Facebook** y acceso a **Meta Developers**.
- **Python 3.10 o superior** instalado.
- Un editor de texto (VS Code, etc.).

## 1) Crear App de WhatsApp Cloud API (Meta)
1. Ir a https://developers.facebook.com/ → **Mis Apps** → **Crear App** → Tipo "Business".
2. Agrega el producto **WhatsApp**.
3. En **WhatsApp > Getting started** verás:
   - Un **número de prueba** (sandbox)
   - Tu **Phone Number ID**
   - Tu **WhatsApp Business Account ID**
   - Un **token** temporal; luego crea un **token permanente** (System User + permisos).
4. Copia **Phone Number ID** y **token permanente**.

## 2) Webhook (URL pública)
- Localmente, ejecuta el servidor y expónlo con **ngrok**:
  ```bash
  ngrok http 8000
  ```
- Toma la URL https de ngrok, por ejemplo `https://abcd1234.ngrok.app`.
- En **WhatsApp > Configuration**:
  - **Callback URL**: `https://abcd1234.ngrok.app/webhook`
  - **Verify token**: el que pondrás en `.env` (por ejemplo: `mi-verify-token`).
  - **Suscribe** a `messages`.

## 3) Preparar el proyecto
1. Crea un archivo `.env` copiando el contenido de `.env.template` y completa:
   ```env
   VERIFY_TOKEN=mi-verify-token
   WHATSAPP_TOKEN=TU_TOKEN_PERMANENTE
   PHONE_NUMBER_ID=TU_PHONE_NUMBER_ID
   BASE_PUBLIC_URL=https://abcd1234.ngrok.app
   ```
2. Instala dependencias:
   ```bash
   pip install -r requirements.txt
   ```

## 4) Ejecutar
```bash
uvicorn app:app --host 0.0.0.0 --port 8000
```
Verifica el **/health** en tu navegador: `https://abcd1234.ngrok.app/health` debe mostrar `ok`.

## 5) Probar por WhatsApp
- En **Getting started** podrás **enviarte mensajes** al bot usando el **Try it** o enviando desde tu WhatsApp al número de prueba.
- Escribe cualquier texto. El bot:
  - Te da la **bienvenida** y empieza el formulario.
  - Acepta **OMITIR** para saltar un campo.
  - Con **REINICIAR** borra el caso.
  - Con **REPORTE** genera un **PDF** y te responde con un **enlace**.

## 6) ¿Qué hace el PDF?
Crea un archivo en la carpeta `files/` y lo sirve por web, por ejemplo:
```
https://abcd1234.ngrok.app/files/reporte_XXXXXXXX.pdf
```
Incluye:
- Extracto: Fecha/Hora, Lugar, Zona, Coordenadas, Espacio/Área, Víctimas/Heridos, Armas, GDO, Hipótesis.
- Desarrollo: Cronología, Indicios, Observaciones.

## 7) Producción (ideas)
- Usar **Docker** y desplegar en Render/Railway/Fly.io.
- Guardar sesiones en **Redis** y casos en **PostgreSQL**.
- Plantilla PDF con **logo**, encabezado y **código QR** del enlace.
- Validar campos (fechas, coordenadas), listas desplegables (catálogos), archivos multimedia.

## Comandos dentro de WhatsApp
- `AYUDA` → muestra ayuda.
- `REINICIAR` → reinicia el formulario.
- `REPORTE` → genera PDF y devuelve enlace.
- `OMITIR` → salta un campo.

¡Listo! Si algo no te funciona, revisa `VERIFY_TOKEN`, `BASE_PUBLIC_URL` y que el **Webhook** esté **verificado** en Meta.
