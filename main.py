import os
from fastapi import FastAPI, HTTPException, Request, Form, Response, Cookie
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel
from typing import Optional, List
from database import init_db, get_member_balance, record_transaction, get_member, normalize_code, get_recharges_data, create_new_member
from loyverse_sync import LoyverseClient

app = FastAPI(title="Samwise API — Comunidad Fauna", version="2.2.0")

ADMIN_PIN = os.getenv("ADMIN_PIN", "1234")

@app.on_event("startup")
def startup():
    init_db()

LOYVERSE_TOKEN = os.getenv("LOYVERSE_TOKEN", "")
loyverse_client = LoyverseClient(LOYVERSE_TOKEN)

class TransactionCreate(BaseModel):
    member_code: str
    tx_type: str # 'RECARGA', 'CONSUMO', 'CANJE_SELLOS', 'BREAKAGE'
    amount: float
    payment_method: Optional[str] = "Efectivo"
    receipt_id: Optional[str] = None
    description: Optional[str] = None

# -----------------
# VISTAS WEB & LOGO
# -----------------

@app.get("/logo.jpg")
def get_logo():
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    if os.path.exists(static_dir):
        for f in os.listdir(static_dir):
            if any(ext in f.lower() for ext in [".jpg", ".jpeg", ".png", ".webp"]) and "fauna" in f.lower():
                logo_path = os.path.join(static_dir, f)
                from fastapi.responses import FileResponse
                media = "image/png" if f.lower().endswith(".png") else "image/jpeg"
                return FileResponse(logo_path, media_type=media)
    # Elegante fallback visual en caso de que aún no se copie la imagen
    return Response(content='''<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" viewBox="0 0 200 200">
        <rect width="200" height="200" rx="30" fill="#1c1917"/>
        <circle cx="100" cy="100" r="75" fill="none" stroke="#d97706" stroke-width="3" stroke-dasharray="6,4"/>
        <text x="100" y="95" font-family="serif" font-size="20" font-weight="bold" fill="#f59e0b" text-anchor="middle" letter-spacing="2">LA FAUNA</text>
        <text x="100" y="118" font-family="sans-serif" font-size="10" font-weight="600" fill="#a8a29e" text-anchor="middle" letter-spacing="3">CAFETERÍA &amp; LIBROS</text>
    </svg>''', media_type="image/svg+xml")

@app.get("/", response_class=HTMLResponse)
def home():
    return RedirectResponse(url="/consulta")

@app.get("/consulta", response_class=HTMLResponse)
def consulta_form():
    return """
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>La Fauna · Comunidad Fauna</title>
        <script src="https://cdn.tailwindcss.com"></script>
    </head>
    <body class="bg-stone-950 text-stone-100 min-h-screen flex items-center justify-center p-4 font-sans">
        <div class="max-w-md w-full bg-stone-900 rounded-3xl p-8 border border-stone-800 shadow-2xl">
            <div class="text-center mb-8">
                <!-- LOGO LA FAUNA -->
                <div class="inline-block p-1 bg-stone-950 rounded-3xl border border-amber-500/30 shadow-2xl mb-4">
                    <img src="/logo.jpg" alt="La Fauna" class="w-24 h-24 rounded-2xl object-contain mx-auto">
                </div>
                <h1 class="text-2xl font-bold tracking-tight text-white font-serif">La Fauna</h1>
                <p class="text-xs uppercase tracking-widest text-amber-400 mt-1 font-semibold">Cafetería &amp; Librería · Comunidad Fauna</p>
            </div>

            <form action="/buscar" method="POST" class="space-y-4">
                <div>
                    <label class="block text-xs font-semibold uppercase tracking-wider text-stone-400 mb-2">
                        Identificador de Argonauta
                    </label>
                    <input type="text" name="code" placeholder="Ej: Argonauta 01 o 01" required
                        class="w-full px-4 py-3.5 rounded-xl bg-stone-950 border border-stone-700 text-white placeholder-stone-600 focus:outline-none focus:border-amber-500 focus:ring-1 focus:ring-amber-500 text-center uppercase tracking-widest font-mono text-lg font-bold">
                </div>
                <button type="submit" 
                    class="w-full py-4 rounded-xl bg-gradient-to-r from-amber-600 via-amber-700 to-amber-800 text-amber-50 font-bold hover:brightness-110 active:scale-[0.99] transition shadow-lg shadow-amber-900/30">
                    Consultar Credencial
                </button>
            </form>

            <div class="mt-8 pt-6 border-t border-stone-800 text-center">
                <p class="text-xs text-stone-400">Argonautas de prueba:</p>
                <div class="flex justify-center gap-2 mt-2">
                    <a href="/saldo/Argonauta 01" class="text-xs bg-stone-800 hover:bg-stone-700 px-3 py-1.5 rounded-lg text-amber-300 font-mono">Argonauta 01</a>
                    <a href="/saldo/Argonauta 02" class="text-xs bg-stone-800 hover:bg-stone-700 px-3 py-1.5 rounded-lg text-amber-300 font-mono">Argonauta 02</a>
                    <a href="/saldo/Argonauta 03" class="text-xs bg-stone-800 hover:bg-stone-700 px-3 py-1.5 rounded-lg text-amber-300 font-mono">Argonauta 03</a>
                </div>
            </div>
        </div>
    </body>
    </html>
    """

@app.post("/buscar")
def buscar_saldo(code: str = Form(...)):
    norm = normalize_code(code)
    return RedirectResponse(url=f"/saldo/{norm}", status_code=303)

# -------------------------------------------------------------
# AUTO-REGISTRO POR CÓDIGO QR SEGÚN TIPO DE AFILIACIÓN
# -------------------------------------------------------------

AFFILIATION_CONFIG = {
    "fauna": {
        "name": "Comunidad Fauna",
        "title": "Comunidad Fauna",
        "benefit": "Acumula sellos + Bebida de cumpleaños gratis",
        "badge": "Membresía Base",
        "theme": "from-slate-900 via-sky-950 to-blue-950",
        "btn": "from-sky-500 to-blue-600"
    },
    "estudiante": {
        "name": "Comunidad Fauna — Estudiante",
        "title": "Comunidad Fauna — Estudiante",
        "benefit": "10% de descuento en consumo + Acumula sellos + Bebida de cumpleaños gratis",
        "badge": "10% Descuento · 1 Año Vigente",
        "theme": "from-slate-900 via-emerald-950 to-slate-950",
        "btn": "from-emerald-500 to-teal-600"
    },
    "argonauta": {
        "name": "Comunidad Fauna — Argonáuta",
        "title": "Comunidad Fauna — Argonáuta",
        "benefit": "5% de descuento en Librería y Barra + Acumula sellos + Bebida de cumpleaños gratis",
        "badge": "5% Librería & Restaurante",
        "theme": "from-slate-900 via-indigo-950 to-slate-950",
        "btn": "from-indigo-500 to-indigo-600"
    },
    "escritor": {
        "name": "Comunidad Fauna — Escritor",
        "title": "Comunidad Fauna — Escritor",
        "benefit": "5% de descuento en Librería y Barra + Acumula sellos + Bebida de cumpleaños gratis",
        "badge": "5% Librería & Restaurante",
        "theme": "from-slate-900 via-purple-950 to-slate-950",
        "btn": "from-purple-500 to-purple-600"
    },
    "artes": {
        "name": "Comunidad Fauna — Artes",
        "title": "Comunidad Fauna — Artes",
        "benefit": "5% de descuento especial + Acumula sellos + Bebida de cumpleaños gratis",
        "badge": "5% Descuento Especial",
        "theme": "from-slate-900 via-cyan-950 to-slate-950",
        "btn": "from-cyan-500 to-blue-600"
    }
}

SLUG_ALIASES = {
    "regular": "fauna",
    "comunidad-fauna": "fauna",
    "grey-creativa": "artes",
    "arte": "artes"
}

@app.get("/registro/{slug}", response_class=HTMLResponse)
def formulario_registro(slug: str):
    clean_slug = slug.strip().lower()
    resolved_slug = SLUG_ALIASES.get(clean_slug, clean_slug)
    config = AFFILIATION_CONFIG.get(resolved_slug, AFFILIATION_CONFIG["fauna"])
    
    return f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Afiliación {config['name']} | Comunidad Fauna</title>
        <script src="https://cdn.tailwindcss.com"></script>
    </head>
    <body class="bg-stone-950 text-stone-100 min-h-screen p-4 flex justify-center items-center font-sans">
        <div class="max-w-md w-full bg-stone-900 rounded-3xl p-6 sm:p-8 border border-stone-800 shadow-2xl space-y-6">
            
            <div class="text-center">
                <div class="inline-block p-1 bg-stone-950 rounded-2xl border border-amber-500/30 shadow-lg mb-1">
                    <img src="/logo.jpg" alt="La Fauna" class="w-16 h-16 rounded-xl object-contain mx-auto">
                </div>
            </div>

            <!-- HEADER CON DISEÑO SEGÚN AFILIACIÓN -->
            <div class="rounded-2xl p-5 bg-gradient-to-br from-stone-900 via-stone-800 to-amber-950 border border-amber-500/30 text-center shadow-lg">
                <span class="inline-block text-xs uppercase tracking-widest font-bold px-3 py-1 bg-amber-500/10 text-amber-300 border border-amber-500/30 rounded-full mb-2">
                    {config['badge']}
                </span>
                <h1 class="text-xl font-extrabold text-white font-serif tracking-tight">{config['title']}</h1>
                <p class="text-xs text-amber-100/90 mt-1.5 max-w-xs mx-auto leading-relaxed">{config['benefit']}</p>
            </div>

            <!-- FORMULARIO -->
            <form action="/registro/{clean_slug}" method="POST" class="space-y-4">
                <div>
                    <label class="block text-xs font-semibold uppercase tracking-wider text-stone-400 mb-1.5">
                        Nombre Completo
                    </label>
                    <input type="text" name="name" placeholder="Ej: Sofía Morales" required
                        class="w-full px-4 py-3 rounded-xl bg-stone-950 border border-stone-800 text-white text-sm focus:outline-none focus:border-amber-500">
                </div>

                <div>
                    <label class="block text-xs font-semibold uppercase tracking-wider text-stone-400 mb-1.5">
                        Correo Electrónico
                    </label>
                    <input type="email" name="email" placeholder="sofia@ejemplo.com" required
                        class="w-full px-4 py-3 rounded-xl bg-stone-950 border border-stone-800 text-white text-sm focus:outline-none focus:border-amber-500">
                </div>

                <div>
                    <label class="block text-xs font-semibold uppercase tracking-wider text-stone-400 mb-1.5">
                        Teléfono / WhatsApp
                    </label>
                    <input type="tel" name="phone" placeholder="777 123 4567" required
                        class="w-full px-4 py-3 rounded-xl bg-stone-950 border border-stone-800 text-white text-sm focus:outline-none focus:border-amber-500">
                </div>

                <div>
                    <div class="flex items-center justify-between mb-1.5">
                        <label class="block text-xs font-semibold uppercase tracking-wider text-amber-400">
                            Fecha de Cumpleaños 🎂
                        </label>
                        <span class="text-[10px] text-stone-400">Bebida de regalo</span>
                    </div>
                    <input type="date" name="birthdate" required
                        class="w-full px-4 py-3 rounded-xl bg-stone-950 border border-stone-800 text-white text-sm focus:outline-none focus:border-amber-500">
                </div>

                <div class="pt-2">
                    <button type="submit" 
                        class="w-full py-4 rounded-xl bg-gradient-to-r from-amber-600 via-amber-700 to-amber-800 text-amber-50 font-bold hover:brightness-110 active:scale-[0.99] transition shadow-lg shadow-amber-900/30 text-sm">
                        Completar Registro y Obtener Credencial
                    </button>
                </div>
            </form>

            <p class="text-center text-[11px] text-stone-500">
                La Fauna · Cafetería &amp; Librería · Comunidad Fauna
            </p>
        </div>
    </body>
    </html>
    """

@app.post("/registro/{slug}")
def procesar_registro(
    slug: str,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    birthdate: str = Form(...)
):
    clean_slug = slug.strip().lower()
    resolved_slug = SLUG_ALIASES.get(clean_slug, clean_slug)
    config = AFFILIATION_CONFIG.get(resolved_slug, AFFILIATION_CONFIG["fauna"])
    affiliation_type = config["name"]
    
    new_member = create_new_member(
        name=name,
        email=email,
        phone=phone,
        birthdate=birthdate,
        affiliation_type=affiliation_type
    )
    
    # Redirigir directamente a su credencial digital interactiva
    return RedirectResponse(url=f"/saldo/{new_member['code']}", status_code=303)

@app.get("/saldo/{member_code}", response_class=HTMLResponse)
def ver_saldo(member_code: str):
    data = get_member_balance(member_code)
    if not data:
        return HTMLResponse(content=f"""
        <!DOCTYPE html>
        <html lang="es"><head><meta charset="UTF-8"><title>No Encontrado · Comunidad Fauna</title><script src="https://cdn.tailwindcss.com"></script></head>
        <body class="bg-stone-950 text-stone-100 min-h-screen flex items-center justify-center p-4">
            <div class="max-w-md w-full bg-stone-900 p-8 rounded-3xl text-center border border-stone-800">
                <div class="text-4xl mb-4">🔍</div>
                <h2 class="text-xl font-bold mb-2 font-serif">Argonauta no encontrado</h2>
                <p class="text-stone-400 text-sm mb-6">El código <b>{member_code}</b> no está registrado en Comunidad Fauna.</p>
                <a href="/consulta" class="inline-block px-6 py-2.5 bg-amber-600 hover:bg-amber-500 text-white font-bold rounded-xl text-sm transition">Volver</a>
            </div>
        </body></html>
        """, status_code=404)

    # History list
    history_rows = ""
    for tx in data["history"]:
        is_pos = tx["tx_type"] in ["RECARGA"]
        color = "text-emerald-400" if is_pos else "text-rose-400"
        sign = "+" if is_pos else "-"
        date_str = tx["created_at"][:16].replace("T", " ")
        history_rows += f"""
        <div class="flex items-center justify-between py-2.5 border-b border-slate-800 last:border-0 text-sm">
            <div>
                <p class="font-medium text-slate-200">{tx['description'] or tx['tx_type']}</p>
                <p class="text-xs text-slate-500">{date_str}</p>
            </div>
            <div class="text-right">
                <div class="font-mono font-bold {color}">{sign}${tx['amount']:.2f}</div>
                {f'<div class="text-[10px] text-amber-400 font-mono">+{tx["stamps_delta"]} sellos</div>' if tx["stamps_delta"] > 0 else ''}
            </div>
        </div>
        """
    if not history_rows:
        history_rows = '<p class="text-xs text-slate-500 text-center py-4">Aún no hay movimientos registrados.</p>'

    # Rewards catalog cards
    rewards_cards = ""
    for rw in data["rewards"]:
        can_redeem = data["stamps"] >= rw["stamps_cost"]
        btn_class = "bg-amber-500 hover:bg-amber-400 text-slate-950" if can_redeem else "bg-slate-800 text-slate-600 cursor-not-allowed"
        rewards_cards += f"""
        <div class="p-3 bg-slate-950 rounded-2xl border border-slate-800 flex items-center justify-between">
            <div>
                <p class="text-xs font-bold text-white">{rw['name']}</p>
                <p class="text-[11px] text-amber-400 font-mono font-semibold">{rw['stamps_cost']} sellos</p>
            </div>
            <form action="/api/v1/canjear-premio" method="POST">
                <input type="hidden" name="member_code" value="{data['code']}">
                <input type="hidden" name="reward_name" value="{rw['name']}">
                <input type="hidden" name="stamps_cost" value="{rw['stamps_cost']}">
                <button type="submit" {'disabled' if not can_redeem else ''}
                    class="px-3 py-1.5 rounded-xl text-xs font-bold transition {btn_class}">
                    Canjear
                </button>
            </form>
        </div>
        """

    disc_pct = int(data["discount_rate"] * 100)

    return f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{data['code']} · Comunidad Fauna</title>
        <script src="https://cdn.tailwindcss.com"></script>
    </head>
    <body class="bg-stone-950 text-stone-100 min-h-screen p-4 flex justify-center items-start pt-6 sm:pt-10 font-sans">
        <div class="max-w-md w-full space-y-4">
            
            <!-- HEADER -->
            <div class="flex items-center justify-between px-2">
                <a href="/consulta" class="text-xs text-stone-400 hover:text-white transition flex items-center gap-1">
                    ← Volver
                </a>
                <div class="flex items-center gap-2">
                    <img src="/logo.jpg" alt="La Fauna" class="w-6 h-6 rounded-lg object-contain">
                    <span class="text-xs font-serif font-bold text-amber-400 tracking-wider">LA FAUNA</span>
                </div>
            </div>

            <!-- CARD PRINCIPAL: NAVEGANTE ARGONAUTA -->
            <div class="rounded-3xl p-6 bg-gradient-to-br from-stone-900 via-stone-800 to-amber-950 shadow-2xl relative overflow-hidden border border-amber-500/30 text-white">
                <div class="absolute -right-4 -bottom-4 text-9xl opacity-5 select-none font-serif">🐾</div>
                
                <div class="flex justify-between items-start mb-6">
                    <div class="flex items-center gap-3">
                        <div class="p-1 bg-stone-950 rounded-2xl border border-amber-500/40 shadow-md">
                            <img src="/logo.jpg" alt="La Fauna" class="w-12 h-12 rounded-xl object-contain">
                        </div>
                        <div>
                            <p class="text-[10px] uppercase tracking-widest font-bold text-amber-400">Credencial Oficial</p>
                            <h2 class="text-xl font-extrabold text-white mt-0.5 font-mono">{data['code']}</h2>
                            <p class="text-xs text-stone-300 font-medium">{data['name']}</p>
                        </div>
                    </div>
                    <span class="text-xs font-semibold bg-amber-500/20 text-amber-300 border border-amber-500/30 px-2.5 py-1 rounded-xl">
                        {data['affiliation_type']} {f'(-{disc_pct}%)' if disc_pct > 0 else ''}
                    </span>
                </div>

                <!-- SALDO CASH -->
                <div class="mt-4 flex justify-between items-end">
                    <div>
                        <p class="text-xs text-stone-400 font-medium">Saldo Prepago (Cash)</p>
                        <div class="text-3xl font-extrabold text-white font-mono tracking-tight mt-0.5">
                            ${data['cash_balance']:.2f} <span class="text-xs font-normal text-amber-400">MXN</span>
                        </div>
                    </div>
                    <!-- SELLOS -->
                    <div class="text-right">
                        <p class="text-xs text-stone-400 font-medium">Sellos Acumulados</p>
                        <div class="text-3xl font-extrabold text-amber-400 font-mono tracking-tight mt-0.5">
                            {data['stamps']:.0f} <span class="text-xs font-normal text-amber-200">🏷️</span>
                        </div>
                    </div>
                </div>

                <div class="mt-5 pt-3 border-t border-stone-800/80 flex justify-between items-center text-[11px] text-stone-400">
                    <span>La Fauna · Comunidad Fauna</span>
                    <span>6 sellos = 1 Bebida de cortesía</span>
                </div>
            </div>

            <!-- CÓDIGO QR PERSONAL PARA ESCANEO EN CAJA -->
            <div class="bg-stone-900 rounded-3xl p-5 border border-stone-800 text-center shadow-lg">
                <p class="text-xs font-bold uppercase tracking-wider text-amber-300 mb-3">Muestra este código en mostrador</p>
                <div class="inline-block p-3 bg-white rounded-2xl shadow-xl">
                    <img src="/api/v1/qr/{data['code']}" alt="QR {data['code']}" class="w-40 h-40 object-contain mx-auto">
                </div>
                <p class="text-sm font-mono font-extrabold text-amber-400 mt-2.5 tracking-wider">{data['code']}</p>
                <p class="text-[11px] text-stone-400 mt-0.5">{data['affiliation_type']}</p>
            </div>

            <!-- SIMULADOR OPERATIVO EN CAJA -->
            <div class="bg-stone-900 rounded-2xl p-4 border border-stone-800">
                <p class="text-xs font-bold uppercase tracking-wider text-stone-400 mb-2.5 text-center">Acciones Rápidas de Operador</p>
                <div class="grid grid-cols-2 gap-2">
                    <form action="/api/v1/simular-recarga" method="POST">
                        <input type="hidden" name="member_code" value="{data['code']}">
                        <input type="hidden" name="amount" value="100.0">
                        <button type="submit" class="w-full py-2.5 bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30 rounded-xl text-xs font-bold transition">
                            + Recargar $100 Cash
                        </button>
                    </form>
                    <form action="/api/v1/simular-consumo" method="POST">
                        <input type="hidden" name="member_code" value="{data['code']}">
                        <input type="hidden" name="amount" value="50.0">
                        <button type="submit" class="w-full py-2.5 bg-amber-600/20 hover:bg-amber-600/30 text-amber-300 border border-amber-500/30 rounded-xl text-xs font-bold transition">
                            - Consumo $50 (Suma sellos)
                        </button>
                    </form>
                </div>
            </div>

            <!-- GALERÍA DE RECOMPENSAS POR SELLOS -->
            <div class="bg-stone-900 rounded-3xl p-5 border border-stone-800 shadow-lg space-y-3">
                <div class="flex items-center justify-between">
                    <h3 class="text-sm font-bold text-white flex items-center gap-1.5 font-serif">
                        <span>🎁 Catálogo de Premios</span>
                    </h3>
                    <span class="text-xs text-amber-400 font-mono font-semibold">Tus sellos: {data['stamps']:.0f}</span>
                </div>
                <div class="space-y-2">
                    {rewards_cards}
                </div>
            </div>

            <!-- HISTORIAL -->
            <div class="bg-stone-900 rounded-3xl p-5 border border-stone-800 shadow-lg">
                <h3 class="text-sm font-bold text-white mb-3 flex items-center justify-between font-serif">
                    <span>Últimos Movimientos</span>
                    <span class="text-xs text-stone-500 font-sans">Samwise Ledger</span>
                </h3>
                <div class="space-y-1">
                    {history_rows}
                </div>
            </div>

            <p class="text-center text-[11px] text-stone-500">
                La Fauna · Cafetería &amp; Librería · Cuernavaca
            </p>
        </div>
    </body>
    </html>
    """

# -----------------
# API REST (JSON)
# -----------------

@app.get("/api/v1/qr/{code}")
def generar_qr_miembro(code: str):
    import io, qrcode
    clean_code = normalize_code(code)
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(clean_code)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return Response(content=buf.getvalue(), media_type="image/png")

@app.get("/api/v1/balance/{member_code}")
def api_get_balance(member_code: str):
    res = get_member_balance(member_code)
    if not res:
        raise HTTPException(status_code=404, detail="Argonauta no encontrado")
    return res

@app.post("/api/v1/transaction")
def api_create_transaction(tx: TransactionCreate):
    m = get_member(tx.member_code)
    if not m:
        raise HTTPException(status_code=404, detail="Argonauta no registrado")
    
    updated = record_transaction(
        member_code=tx.member_code,
        tx_type=tx.tx_type,
        amount=tx.amount,
        payment_method=tx.payment_method,
        receipt_id=tx.receipt_id,
        description=tx.description
    )
    return {"status": "success", "data": updated}

@app.post("/api/v1/simular-recarga")
def simular_recarga(member_code: str = Form(...), amount: float = Form(...)):
    record_transaction(
        member_code=member_code,
        tx_type="RECARGA",
        amount=amount,
        payment_method="Efectivo en Barra",
        description="Recarga Prepago Cash"
    )
    return RedirectResponse(url=f"/saldo/{member_code}", status_code=303)

@app.post("/api/v1/simular-consumo")
def simular_consumo(member_code: str = Form(...), amount: float = Form(...)):
    record_transaction(
        member_code=member_code,
        tx_type="CONSUMO",
        amount=amount,
        payment_method="Monedero Argonauta",
        description="Consumo en Cafetería"
    )
    return RedirectResponse(url=f"/saldo/{member_code}", status_code=303)

@app.post("/api/v1/canjear-premio")
def canjear_premio(member_code: str = Form(...), reward_name: str = Form(...), stamps_cost: float = Form(...)):
    data = get_member_balance(member_code)
    if not data or data["stamps"] < stamps_cost:
        raise HTTPException(status_code=400, detail="Sellos insuficientes")
        
    record_transaction(
        member_code=member_code,
        tx_type="CANJE_SELLOS",
        amount=stamps_cost,
        payment_method="Sellos Comunidad Fauna",
        description=f"¡Canjeaste: {reward_name}!"
    )
    return RedirectResponse(url=f"/saldo/{member_code}", status_code=303)

# -------------------------------------------------------------
# MÓDULO EXCLUSIVO DE RECARGAS / TESORERÍA (PROTEGIDO POR PIN)
# -------------------------------------------------------------

@app.get("/recargas", response_class=HTMLResponse)
def vista_recargas(request: Request):
    auth_cookie = request.cookies.get("samwise_admin_auth")
    if auth_cookie != "authenticated":
        # Mostrar pantalla de PIN
        return f"""
        <!DOCTYPE html>
        <html lang="es">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Acceso Administrador | La Fauna</title>
            <script src="https://cdn.tailwindcss.com"></script>
        </head>
        <body class="bg-stone-950 text-stone-100 min-h-screen flex items-center justify-center p-4 font-sans">
            <div class="max-w-sm w-full bg-stone-900 rounded-3xl p-8 border border-stone-800 shadow-2xl text-center">
                <div class="inline-block p-1 bg-stone-950 rounded-2xl border border-amber-500/30 shadow-lg mb-3">
                    <img src="/logo.jpg" alt="La Fauna" class="w-16 h-16 rounded-xl object-contain mx-auto">
                </div>
                <h1 class="text-xl font-bold text-white font-serif">La Fauna</h1>
                <p class="text-xs text-amber-400 font-medium mt-0.5 mb-6">Módulo de Tesorería &amp; Recargas · Comunidad Fauna</p>
                
                <form action="/recargas/login" method="POST" class="space-y-4">
                    <div>
                        <input type="password" name="pin" maxlength="8" placeholder="Ingresa PIN" autofocus required
                            class="w-full px-4 py-3.5 rounded-xl bg-stone-950 border border-stone-700 text-white placeholder-stone-600 focus:outline-none focus:border-amber-400 text-center font-mono text-2xl tracking-widest font-bold">
                    </div>
                    <button type="submit" 
                        class="w-full py-3.5 rounded-xl bg-gradient-to-r from-amber-600 to-amber-700 text-white font-bold hover:brightness-110 active:scale-[0.99] transition shadow-lg shadow-amber-900/30 text-sm">
                        Desbloquear Panel
                    </button>
                </form>
                
                <p class="text-[11px] text-stone-500 mt-6">
                    Comunidad Fauna · Seguridad Interna
                </p>
            </div>
        </body>
        </html>
        """

    # Usuario autenticado: Mostrar Dashboard de Recargas
    data = get_recharges_data()
    
    # Filas de la tabla de recargas
    table_rows = ""
    for r in data["recharges"]:
        dt = r["created_at"][:16].replace("T", " ")
        badge_color = "bg-emerald-500/10 text-emerald-400 border-emerald-500/30" if "Efectivo" in r["payment_method"] else "bg-amber-500/10 text-amber-400 border-amber-500/30"
        table_rows += f"""
        <tr class="border-b border-stone-800/60 hover:bg-stone-800/30 transition text-sm">
            <td class="py-3 px-3 font-mono text-xs text-stone-400">{dt}</td>
            <td class="py-3 px-3">
                <span class="font-bold text-white font-mono">{r['member_code']}</span>
                <span class="block text-xs text-stone-400">{r['member_name'] or 'Argonauta'}</span>
            </td>
            <td class="py-3 px-3 font-mono font-bold text-emerald-400 text-base">
                +${r['amount']:.2f}
            </td>
            <td class="py-3 px-3">
                <span class="text-xs px-2.5 py-1 rounded-lg border {badge_color} font-medium">
                    {r['payment_method']}
                </span>
            </td>
            <td class="py-3 px-3 text-xs text-stone-400">
                {r['description'] or '-'}
            </td>
        </tr>
        """
        
    if not table_rows:
        table_rows = '<tr><td colspan="5" class="py-8 text-center text-xs text-stone-500">No se han registrado recargas aún.</td></tr>'

    # Opciones de Argonautas para el selector
    options_members = ""
    for m in data["members"]:
        options_members += f'<option value="{m["code"]}">{m["code"]} — {m["name"]} ({m["affiliation_type"]})</option>'

    # Desglose de métodos en tarjetas pequeñas
    methods_html = ""
    for bm in data["by_method"]:
        methods_html += f"""
        <div class="bg-stone-900 p-3.5 rounded-2xl border border-stone-800">
            <p class="text-xs text-stone-400 font-medium">{bm['payment_method']}</p>
            <p class="text-base font-bold font-mono text-white mt-0.5">${bm['total']:.2f}</p>
            <p class="text-[10px] text-stone-500">{bm['count']} operaciones</p>
        </div>
        """

    return f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Tesorería La Fauna | Comunidad Fauna</title>
        <script src="https://cdn.tailwindcss.com"></script>
    </head>
    <body class="bg-stone-950 text-stone-100 min-h-screen p-4 sm:p-8 font-sans">
        <div class="max-w-4xl mx-auto space-y-6">
            
            <!-- BARRA SUPERIOR -->
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-stone-800">
                <div class="flex items-center gap-3">
                    <div class="p-1 bg-stone-900 rounded-2xl border border-amber-500/40 shadow-md">
                        <img src="/logo.jpg" alt="La Fauna" class="w-12 h-12 rounded-xl object-contain">
                    </div>
                    <div>
                        <h1 class="text-xl font-bold text-white tracking-tight font-serif">La Fauna · Tesorería</h1>
                        <p class="text-xs text-stone-400 mt-0.5">Control de Pasivo Diferido · <span class="text-amber-400 font-mono font-semibold">Mecánica interna: 8% en consumo</span></p>
                    </div>
                </div>
                <div class="flex items-center gap-2">
                    <a href="/consulta" class="text-xs px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 transition">
                        Ver Buscador Público
                    </a>
                    <a href="/recargas/logout" class="text-xs px-3 py-1.5 rounded-xl bg-rose-500/10 hover:bg-rose-500/20 text-rose-300 border border-rose-500/30 transition">
                        Bloquear Panel 🔒
                    </a>
                </div>
            </div>

            <!-- KPIS PRINCIPALES -->
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div class="bg-gradient-to-br from-slate-900 to-slate-800 p-5 rounded-3xl border border-slate-800 shadow-lg">
                    <p class="text-xs font-semibold uppercase tracking-wider text-slate-400">Total Recaudado (Cash)</p>
                    <div class="text-3xl font-extrabold text-emerald-400 font-mono tracking-tight mt-1">
                        ${data['total_monto']:.2f} <span class="text-xs text-slate-400 font-normal">MXN</span>
                    </div>
                    <p class="text-xs text-slate-500 mt-1">{data['total_count']} recargas registradas</p>
                </div>

                <div class="sm:col-span-2 grid grid-cols-2 sm:grid-cols-3 gap-2">
                    {methods_html if methods_html else '<div class="col-span-3 text-xs text-slate-500 p-4">Sin datos de desglose</div>'}
                </div>
            </div>

            <!-- FORMULARIO DE NUEVA RECARGA -->
            <div class="bg-slate-900 rounded-3xl p-6 border border-slate-800 shadow-xl space-y-4">
                <h2 class="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
                    <span class="w-2 h-2 rounded-full bg-emerald-400"></span>
                    <span>Registrar Nueva Entrada de Prepago</span>
                </h2>

                <form action="/recargas/nueva" method="POST" class="space-y-4">
                    <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
                        <!-- SELECCIÓN DE ARGONAUTA -->
                        <div>
                            <label class="block text-xs font-semibold text-slate-400 mb-1.5">Argonauta</label>
                            <select name="member_code" required
                                class="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-700 text-white text-sm focus:outline-none focus:border-amber-400">
                                {options_members}
                            </select>
                        </div>

                        <!-- MONTO -->
                        <div>
                            <label class="block text-xs font-semibold text-slate-400 mb-1.5">Monto a Abonar ($ MXN)</label>
                            <input type="number" step="10" min="10" name="amount" id="amountInput" placeholder="Ej: 200" required
                                class="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-700 text-white font-mono font-bold text-sm focus:outline-none focus:border-amber-400">
                            <!-- Botones rápidos de monto -->
                            <div class="flex gap-1.5 mt-2">
                                <button type="button" onclick="document.getElementById('amountInput').value=100" class="text-[11px] bg-slate-800 hover:bg-slate-700 px-2 py-0.5 rounded-lg text-slate-300 font-mono">$100</button>
                                <button type="button" onclick="document.getElementById('amountInput').value=200" class="text-[11px] bg-slate-800 hover:bg-slate-700 px-2 py-0.5 rounded-lg text-slate-300 font-mono">$200</button>
                                <button type="button" onclick="document.getElementById('amountInput').value=500" class="text-[11px] bg-slate-800 hover:bg-slate-700 px-2 py-0.5 rounded-lg text-slate-300 font-mono">$500</button>
                                <button type="button" onclick="document.getElementById('amountInput').value=1000" class="text-[11px] bg-slate-800 hover:bg-slate-700 px-2 py-0.5 rounded-lg text-slate-300 font-mono">$1,000</button>
                            </div>
                        </div>

                        <!-- MÉTODO DE PAGO -->
                        <div>
                            <label class="block text-xs font-semibold text-slate-400 mb-1.5">Método de Ingreso</label>
                            <select name="payment_method" required
                                class="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-700 text-white text-sm focus:outline-none focus:border-amber-400">
                                <option value="Efectivo en Caja">💵 Efectivo en Caja</option>
                                <option value="Transferencia SPEI">📲 Transferencia SPEI</option>
                                <option value="Tarjeta Terminal">💳 Tarjeta de Débito/Crédito</option>
                                <option value="Otro">Otro Comprobante</option>
                            </select>
                        </div>
                    </div>

                    <div class="grid grid-cols-1 sm:grid-cols-4 gap-4 items-end">
                        <div class="sm:col-span-3">
                            <label class="block text-xs font-semibold text-slate-400 mb-1.5">Nota o Folio de Comprobante (Opcional)</label>
                            <input type="text" name="notes" placeholder="Ej: Folio transferencia 9831 / Turno Matutino"
                                class="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-700 text-white text-xs focus:outline-none focus:border-amber-400">
                        </div>
                        <div>
                            <button type="submit"
                                class="w-full py-2.5 bg-gradient-to-r from-emerald-500 to-emerald-600 hover:brightness-110 text-slate-950 font-bold rounded-xl text-sm transition shadow-lg shadow-emerald-500/20">
                                Abonar Saldo ＋
                            </button>
                        </div>
                    </div>
                </form>
            </div>

            <!-- TABLA DE MOVIMIENTOS EXCLUSIVA DE RECARGAS -->
            <div class="bg-slate-900 rounded-3xl p-6 border border-slate-800 shadow-xl space-y-4">
                <div class="flex items-center justify-between">
                    <h3 class="text-sm font-bold text-white flex items-center gap-2">
                        <span>📋 Libro de Ingresos de Recargas (Ledger)</span>
                    </h3>
                    <span class="text-xs text-slate-500">Últimas 100 operaciones</span>
                </div>

                <div class="overflow-x-auto">
                    <table class="w-full text-left border-collapse">
                        <thead>
                            <tr class="border-b border-slate-800 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                                <th class="py-2.5 px-3">Fecha y Hora</th>
                                <th class="py-2.5 px-3">Argonauta</th>
                                <th class="py-2.5 px-3">Monto Recargado</th>
                                <th class="py-2.5 px-3">Método</th>
                                <th class="py-2.5 px-3">Referencia / Nota</th>
                            </tr>
                        </thead>
                        <tbody>
                            {table_rows}
                        </tbody>
                    </table>
                </div>
            </div>

            <p class="text-center text-xs text-slate-600">
                Samwise Engine · Módulo de Recargas NIF D-1 / IFRS 15 · Cuernavaca
            </p>
        </div>
    </body>
    </html>
    """

@app.post("/recargas/login")
def login_recargas(pin: str = Form(...)):
    if pin == ADMIN_PIN:
        response = RedirectResponse(url="/recargas", status_code=303)
        response.set_cookie(key="samwise_admin_auth", value="authenticated", max_age=86400, httponly=True)
        return response
    else:
        return HTMLResponse(content="""
        <!DOCTYPE html><html lang="es"><head><meta charset="UTF-8"><script src="https://cdn.tailwindcss.com"></script></head>
        <body class="bg-slate-950 text-white min-h-screen flex items-center justify-center p-4">
            <div class="max-w-sm w-full bg-slate-900 p-8 rounded-3xl text-center border border-slate-800">
                <div class="text-3xl mb-3 text-rose-500">⛔</div>
                <h2 class="text-lg font-bold mb-1">PIN Incorrecto</h2>
                <p class="text-xs text-slate-400 mb-6">El PIN ingresado no es válido para acceder a Tesorería.</p>
                <a href="/recargas" class="px-5 py-2.5 bg-amber-500 text-slate-950 font-bold rounded-xl text-xs">Intentar de nuevo</a>
            </div>
        </body></html>
        """, status_code=401)

@app.get("/recargas/logout")
def logout_recargas():
    response = RedirectResponse(url="/recargas", status_code=303)
    response.delete_cookie(key="samwise_admin_auth")
    return response

@app.post("/recargas/nueva")
def registrar_recarga_admin(
    request: Request,
    member_code: str = Form(...),
    amount: float = Form(...),
    payment_method: str = Form(...),
    notes: Optional[str] = Form(None)
):
    auth_cookie = request.cookies.get("samwise_admin_auth")
    if auth_cookie != "authenticated":
        raise HTTPException(status_code=401, detail="No autorizado")

    desc = f"Recarga Admin: {notes}" if notes else "Recarga en Módulo Administrativo"
    record_transaction(
        member_code=member_code,
        tx_type="RECARGA",
        amount=amount,
        payment_method=payment_method,
        description=desc
    )
    return RedirectResponse(url="/recargas", status_code=303)

