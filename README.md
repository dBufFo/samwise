# 🐾 Samwise — Backend & API de la Comunidad Fauna (La Fauna)

Backend en Python (FastAPI + SQLite) para el sistema de **Monedero Prepago, Fidelización por Sellos y Reconocimiento de Breakage (NIF D-1 / IFRS 15)** para la **Comunidad Fauna** (**La Fauna**, Cafetería & Librería en Cuernavaca), integrado con **Loyverse POS** y pases digitales de **Google Wallet / Apple Wallet**.

---

## 🏛️ Conceptos y Branding
* **Proyecto Técnico:** `samwise`
* **Marca / Comunidad:** `La Fauna` / `Comunidad Fauna`
* **Identificador de Miembro:** `Argonauta 01`, `Argonauta 02`, `Argonauta 03`, etc.
* **Mecánica de Sellos:** Acumulación del 8% sobre el gasto en consumo (no sobre recargas). 6 sellos = 1 bebida de cortesía.

---

## 🚀 Despliegue en la Nube (Render.com)

1. Crear un repositorio en GitHub llamado `samwise`.
2. En Render.com: **New +** > **Web Service** > Conectar `samwise`.
3. Render detectará automáticamente `render.yaml`:
   * **Build Command:** `pip install -r requirements.txt`
   * **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. URL en producción: `https://samwise-rk84.onrender.com`.

---

## 🔗 Rutas Principales
* Buscador público: `/consulta`
* Credencial digital: `/saldo/Argonauta 01`
* Auto-registro por categoría: `/registro/comunidad-fauna`, `/registro/estudiante`, `/registro/argonauta`, `/registro/escritor`, `/registro/artes`
* Tesorería y recargas (PIN admin): `/recargas`
* Logo oficial: `/logo.jpg` (servido desde `static/la_fauna.jpg`)
* Documentación Swagger: `/docs`

---

## 👥 Afiliaciones Oficiales (Comunidad Fauna)
* **Comunidad Fauna (Base):** Acumula sellos + Bebida de cumpleaños gratis (0% desc.).
* **Comunidad Fauna — Estudiante:** 10% de descuento en consumo + Acumula sellos + Bebida de cumpleaños gratis.
* **Comunidad Fauna — Argonáuta:** 5% descuento en Librería y Barra + Acumula sellos + Bebida de cumpleaños gratis.
* **Comunidad Fauna — Escritor:** 5% descuento en Librería y Barra + Acumula sellos + Bebida de cumpleaños gratis.
* **Comunidad Fauna — Artes:** 5% descuento especial + Acumula sellos + Bebida de cumpleaños gratis.

---

## 💻 Ejecución Local

```bash
cd /Users/macbook/samwise
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

* Consultar credencial: `http://localhost:8000/consulta`
* Ver Argonauta 01: `http://localhost:8000/saldo/Argonauta 01`
* Documentación Swagger: `http://localhost:8000/docs`
