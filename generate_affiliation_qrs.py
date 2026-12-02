import os
import qrcode
from PIL import Image, ImageDraw

out_dir = os.path.expanduser('~/Downloads/qrs_afiliaciones_fauna')
os.makedirs(out_dir, exist_ok=True)

affiliations = [
    (
        'comunidad-fauna', 
        'COMUNIDAD FAUNA', 
        'Acumula sellos + Bebida de cumpleaños gratis', 
        '#0284c7'
    ),
    (
        'estudiante', 
        'COMUNIDAD FAUNA — ESTUDIANTE', 
        '10% de desc. + Acumula sellos + Bebida de cumpleaños gratis', 
        '#059669'
    ),
    (
        'argonauta', 
        'COMUNIDAD FAUNA — ARGONÁUTA', 
        '5% Librería y Barra + Acumula sellos + Bebida de cumpleaños', 
        '#4f46e5'
    ),
    (
        'escritor', 
        'COMUNIDAD FAUNA — ESCRITOR', 
        '5% Librería y Barra + Acumula sellos + Bebida de cumpleaños', 
        '#7c3aed'
    ),
    (
        'artes', 
        'COMUNIDAD FAUNA — ARTES', 
        '5% Descuento Especial + Acumula sellos + Bebida de cumpleaños', 
        '#0891b2'
    )
]

print("Generando las 5 tarjetas QR oficiales de Comunidad Fauna...")
for slug, title, benefit, color in affiliations:
    # URL oficial en la nube de Samwise
    url = f'https://samwise-rk84.onrender.com/registro/{slug}'
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img_qr = qr.make_image(fill_color='#0f172a', back_color='white').convert('RGB')
    
    card_w, card_h = 520, 620
    card = Image.new('RGB', (card_w, card_h), '#ffffff')
    draw = ImageDraw.Draw(card)
    
    # Marcos exteriores elegantes
    draw.rectangle([14, 14, card_w - 14, card_h - 14], outline=color, width=4)
    draw.rectangle([20, 20, card_w - 20, card_h - 20], outline='#e2e8f0', width=1)
    
    # Encabezado
    draw.text((card_w // 2, 45), 'COMUNIDAD FAUNA', fill='#1c1917', anchor='mm')
    draw.text((card_w // 2, 70), 'La Fauna · Escanea para afiliarte en 30 segundos', fill='#78716c', anchor='mm')
    
    # Código QR central
    qr_w, qr_h = img_qr.size
    offset_x = (card_w - qr_w) // 2
    card.paste(img_qr, (offset_x, 95))
    
    # Nombre de la categoría y beneficios
    draw.text((card_w // 2, 500), title, fill=color, anchor='mm')
    draw.text((card_w // 2, 535), benefit, fill='#334155', anchor='mm')
    draw.text((card_w // 2, 565), 'samwise-rk84.onrender.com', fill='#94a3b8', anchor='mm')
    
    filename = f'QR_{slug.replace("-", "_")}.png'
    file_path = os.path.join(out_dir, filename)
    card.save(file_path)
    print(f'✅ Guardado: {filename}')

print(f'\n¡Listo! Las 5 tarjetas QR actualizadas están en: {out_dir}')
