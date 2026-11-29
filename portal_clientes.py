import streamlit as st
from supabase import create_client
import pandas as pd
from datetime import datetime
from PIL import Image
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# -------------------------------------------------------------------------
# CONFIGURACIÓN DE PÁGINA Y ESTÉTICA EJECUTIVA
# -------------------------------------------------------------------------
st.set_page_config(
    page_title="Portal de Clientes | Acceso CJ&D Suministros",
    page_icon="💳",
    layout="centered"
)

st.markdown("""
    <style>
    .stApp { background-color: #f8fafc; }
    </style>
""", unsafe_allow_html=True)

# -------------------------------------------------------------------------
# CONEXIÓN A SUPABASE
# -------------------------------------------------------------------------
SUPABASE_URL = st.secrets["SUPABASE_URL"]
SUPABASE_KEY = st.secrets["SUPABASE_KEY"]

@st.cache_resource
def init_supabase():
    return create_client(SUPABASE_URL, SUPABASE_KEY)

supabase = init_supabase()

def f_moneda(valor):
    return f"$ {int(valor or 0):,.0f}".replace(",", ".")

def obtener_qr_recortado(ruta_imagen="qr_breb.jpg"):
    """Carga el QR completo y agrega un marco blanco de seguridad para lectura óptica."""
    if os.path.exists(ruta_imagen):
        img = Image.open(ruta_imagen).convert("RGB")
        w, h = img.size
        borde = int(w * 0.05)
        lienzo = Image.new("RGB", (w + borde * 2, h + borde * 2), (255, 255, 255))
        lienzo.paste(img, (borde, borde))
        return lienzo
    return None

def validar_acceso_cliente(cedula_val, ultimos_4_val):
    """Consulta y valida la identidad del cliente en Supabase."""
    res_cli = supabase.table("clientes").select("*").eq("cedula", cedula_val).execute()
    if res_cli.data:
        cliente = res_cli.data[0]
        tel_limpio = "".join(c for c in str(cliente.get("telefono", "")) if c.isdigit())
        if tel_limpio.endswith(ultimos_4_val):
            return cliente
    return None

def notificar_pago_por_correo(cliente_nombre, cliente_cedula, producto, cuota_num, monto, metodo, url_comprobante):
    """Envía una alerta inmediata por correo electrónico cuando un cliente reporta un pago."""
    try:
        remitente = st.secrets.get("EMAIL_REMITENTE")
        password = st.secrets.get("EMAIL_PASSWORD")
        destinatario = st.secrets.get("EMAIL_DESTINO")

        if not remitente or not password or not destinatario:
            return

        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"💰 Nuevo Pago Reportado: {cliente_nombre} - {f_moneda(monto)}"
        msg["From"] = f"Portal CJ&D Suministros <{remitente}>"
        msg["To"] = destinatario

        cuerpo_html = f"""
        <html>
          <body style="font-family: Arial, sans-serif; color: #1e293b; line-height: 1.5;">
            <div style="max-width: 550px; border: 1px solid #e2e8f0; border-radius: 8px; padding: 20px;">
              <h2 style="color: #0284c7; margin-top: 0;">Nuevo Comprobante de Pago Recibido</h2>
              <p>Un cliente ha reportado una transferencia desde el Portal Web:</p>
              <table style="width: 100%; border-collapse: collapse; margin: 15px 0;">
                <tr>
                  <td style="padding: 8px; border-bottom: 1px solid #f1f5f9;"><strong>Cliente:</strong></td>
                  <td style="padding: 8px; border-bottom: 1px solid #f1f5f9;">{cliente_nombre} (C.C. {cliente_cedula})</td>
                </tr>
                <tr>
                  <td style="padding: 8px; border-bottom: 1px solid #f1f5f9;"><strong>Producto:</strong></td>
                  <td style="padding: 8px; border-bottom: 1px solid #f1f5f9;">{producto}</td>
                </tr>
                <tr>
                  <td style="padding: 8px; border-bottom: 1px solid #f1f5f9;"><strong>Cuota Reportada:</strong></td>
                  <td style="padding: 8px; border-bottom: 1px solid #f1f5f9;">Cuota #{cuota_num}</td>
                </tr>
                <tr>
                  <td style="padding: 8px; border-bottom: 1px solid #f1f5f9;"><strong>Valor Transferido:</strong></td>
                  <td style="padding: 8px; border-bottom: 1px solid #f1f5f9; color: #16a34a; font-weight: bold;">{f_moneda(monto)}</td>
                </tr>
                <tr>
                  <td style="padding: 8px; border-bottom: 1px solid #f1f5f9;"><strong>Medio de Pago:</strong></td>
                  <td style="padding: 8px; border-bottom: 1px solid #f1f5f9;">{metodo}</td>
                </tr>
              </table>
              <p style="text-align: center; margin-top: 20px;">
                <a href="{url_comprobante}" target="_blank" style="background-color: #0284c7; color: #ffffff; padding: 12px 20px; text-decoration: none; border-radius: 6px; font-weight: bold;">
                  📄 Ver Comprobante Adjunto
                </a>
              </p>
              <p style="font-size: 12px; color: #64748b; margin-top: 20px;">
                Recuerda aprobar este movimiento en tu sistema administrativo (Módulo: Gestión de Cobranza) para descontarlo del saldo del cliente.
              </p>
            </div>
          </body>
        </html>
        """

        msg.attach(MIMEText(cuerpo_html, "html"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(remitente, password)
            server.sendmail(remitente, destinatario, msg.as_string())
    except Exception:
        pass

# -------------------------------------------------------------------------
# ENCABEZADO CORPORATIVO
# -------------------------------------------------------------------------
st.markdown("<h2 style='text-align: center; color: #0284c7; margin-bottom: 0;'>ACCESO CJ&D SUMINISTROS</h2>", unsafe_allow_html=True)
st.markdown("<p style='text-align: center; color: #64748b; font-size: 14px;'>Portal de Consulta de Cartera y Reporte de Pagos</p>", unsafe_allow_html=True)
st.divider()

# -------------------------------------------------------------------------
# PERSISTENCIA DE SESIÓN ANTE RECARGA (F5) MEDIANTE QUERY PARAMS
# -------------------------------------------------------------------------
if "cliente_autenticado" not in st.session_state:
    st.session_state.cliente_autenticado = None

if st.session_state.cliente_autenticado is None and "cc" in st.query_params and "tel" in st.query_params:
    cc_url = str(st.query_params["cc"]).strip()
    tel_url = str(st.query_params["tel"]).strip()
    if cc_url and len(tel_url) == 4:
        cli_recuperado = validar_acceso_cliente(cc_url, tel_url)
        if cli_recuperado:
            st.session_state.cliente_autenticado = cli_recuperado
        else:
            st.query_params.clear()

# -------------------------------------------------------------------------
# PASO 1: AUTENTICACIÓN DEL CLIENTE (CÉDULA + ÚLTIMOS 4 DÍGITOS TELÉFONO)
# -------------------------------------------------------------------------
if not st.session_state.cliente_autenticado:
    with st.container(border=True):
        st.subheader("🔍 Consulta tu Estado de Cuenta")
        st.caption("Ingresa tus datos para visualizar tus productos y plan de pagos.")
        
        col1, col2 = st.columns(2)
        with col1:
            cedula_input = st.text_input("Número de Cédula", placeholder="Ej: 1045678901").strip()
        with col2:
            ultimos_tel = st.text_input("Últimos 4 dígitos de tu celular", max_chars=4, placeholder="Ej: 4521").strip()
            
        if st.button("Consultar mi Cuenta", type="primary", use_container_width=True):
            if cedula_input and len(ultimos_tel) == 4:
                res_cli = supabase.table("clientes").select("*").eq("cedula", cedula_input).execute()
                
                if res_cli.data:
                    cliente = res_cli.data[0]
                    tel_limpio = "".join(c for c in str(cliente.get("telefono", "")) if c.isdigit())
                    
                    if tel_limpio.endswith(ultimos_tel):
                        st.session_state.cliente_autenticado = cliente
                        st.query_params["cc"] = cedula_input
                        st.query_params["tel"] = ultimos_tel
                        st.rerun()
                    else:
                        st.error("Los últimos 4 dígitos del celular no coinciden con nuestros registros.")
                else:
                    st.warning("No encontramos registros asociados a ese número de cédula.")
            else:
                st.warning("Por favor ingresa tu cédula y los últimos 4 dígitos de tu celular.")

# -------------------------------------------------------------------------
# PASO 2: PANEL DE PRODUCTOS, CUOTAS Y PAGOS
# -------------------------------------------------------------------------
else:
    cli = st.session_state.cliente_autenticado
    
    c_top1, c_top2 = st.columns([3, 1])
    with c_top1:
        st.markdown(f"### Hola, **{cli['nombre']}**")
        st.caption(f"C.C. {cli['cedula']}")
    with c_top2:
        if st.button("Cerrar Sesión", use_container_width=True):
            st.query_params.clear()
            st.session_state.cliente_autenticado = None
            st.rerun()
            
    st.divider()
    
    res_ventas = supabase.table("ventas").select("*").eq("cliente_id", cli['id']).order("fecha_venta", desc=True).execute()
    
    if not res_ventas.data:
        st.info("Actualmente no tienes créditos o productos registrados en el sistema.")
    else:
        st.subheader("📦 Tus Productos Adquiridos")
        st.caption("Haz clic sobre un producto para desplegar su plan de pagos y reportar abonos.")
        
        for v in res_ventas.data:
            res_cuotas = supabase.table("plan_pagos").select("*").eq("venta_id", v['id']).order("numero_cuota").execute()
            cuotas = res_cuotas.data or []
            
            res_pagos_rep = supabase.table("pagos").select("*").eq("venta_id", v['id']).eq("estado", "Pendiente").execute()
            pagos_en_revision = res_pagos_rep.data or []
            
            total_venta = int(v.get('monto_total') or 0)
            cuota_inicial = int(v.get('cuota_inicial') or 0)
            pagado_cuotas = sum(int(c.get('pagado') or 0) for c in cuotas)
            saldo_pendiente = total_venta - cuota_inicial - pagado_cuotas
            cuotas_pendientes = [c for c in cuotas if c.get('estado') != 'Cancelada']
            
            estado_etiqueta = "✅ PAZ Y SALVO" if saldo_pendiente <= 0 else f"💳 Saldo Pendiente: {f_moneda(saldo_pendiente)}"
            
            with st.expander(f"**{v['producto']}** | {estado_etiqueta}", expanded=(len(res_ventas.data) == 1)):
                # Confirmación persistente de envío exitoso tras limpiar el formulario
                msg_exito_key = f"pago_enviado_ok_{v['id']}"
                if st.session_state.get(msg_exito_key):
                    st.success(st.session_state[msg_exito_key])
                    del st.session_state[msg_exito_key]

                m1, m2, m3 = st.columns(3)
                m1.metric("Valor Total", f_moneda(total_venta))
                m2.metric("Total Abonado", f_moneda(cuota_inicial + pagado_cuotas))
                m3.metric("Saldo Pendiente", f_moneda(max(0, saldo_pendiente)))
                
                if pagos_en_revision:
                    st.warning(f"⏳ Tienes {len(pagos_en_revision)} pago(s) reportado(s) en proceso de verificación por nuestra área de cartera.")
                
                st.markdown("#### 📅 Plan de Pagos")
                if cuotas:
                    df_mostrar = pd.DataFrame([{
                        "Cuota #": c['numero_cuota'],
                        "Vencimiento": c['fecha_vencimiento'],
                        "Valor Cuota": f_moneda(c.get('monto') or 0),
                        "Abonado": f_moneda(c.get('pagado') or 0),
                        "Estado": "✅ Cancelada" if c.get('estado') == 'Cancelada' else "⏳ Pendiente"
                    } for c in cuotas])
                    
                    st.dataframe(df_mostrar, use_container_width=True, hide_index=True)
                
                # -----------------------------------------------------------------
                # REPORTE DE PAGO HÍBRIDO CON QR BRE-B RECORTADO Y LLAVE OFICIAL
                # -----------------------------------------------------------------
                if cuotas_pendientes and saldo_pendiente > 0:
                    st.divider()
                    st.markdown("#### 📲 Realizar Pago / Reportar Transferencia")
                    
                    # Controlador de reinicio de campos del formulario
                    reset_key = f"reset_cnt_{v['id']}"
                    if reset_key not in st.session_state:
                        st.session_state[reset_key] = 0
                    cnt = st.session_state[reset_key]
                    
                    col_qr, col_form = st.columns([1, 1.3])
                    
                    with col_qr:
                        st.info("**Medios Oficiales de Pago**")
                        img_qr = obtener_qr_recortado("qr_breb.jpg")
                        if img_qr is not None:
                            st.image(img_qr, width=210)
                        st.markdown("""
                        * **Llave Bre-B:** 1129571083
                        * **Titular:** CARLOS JAVIER CRUZ OLIVERA
                        * **Entidad:** Bancolombia / Bre-B
                        """)
                        st.caption("Escanea el QR o transfiere a la llave desde cualquier banco o billetera y adjunta el pantallazo al lado.")
                        
                    with col_form:
                        opciones_cuotas = {
                            f"Cuota #{c['numero_cuota']} - Vence {c['fecha_vencimiento']} ({f_moneda(int(c.get('monto') or 0) - int(c.get('pagado') or 0))})": c 
                            for c in cuotas_pendientes
                        }
                        cuota_sel_label = st.selectbox("Cuota a cancelar:", list(opciones_cuotas.keys()), key=f"sel_c_{v['id']}_{cnt}")
                        cuota_obj = opciones_cuotas[cuota_sel_label]
                        saldo_cuota = max(1000, int(cuota_obj.get('monto') or 0) - int(cuota_obj.get('pagado') or 0))
                        
                        metodo_sel = st.selectbox("Medio utilizado:", ["Llave Bre-B", "QR Bancolombia", "Nequi", "Daviplata", "Transferencia Bancaria"], key=f"met_{v['id']}_{cnt}")
                        monto_rep = st.number_input("Valor transferido ($):", min_value=1000, value=saldo_cuota, step=5000, key=f"mnt_{v['id']}_{cnt}")
                        archivo_soporte = st.file_uploader("Adjuntar comprobante (Imagen o PDF):", type=["png", "jpg", "jpeg", "pdf"], key=f"file_{v['id']}_{cnt}")
                        
                        if st.button("📤 Enviar Comprobante de Pago", type="primary", key=f"btn_pay_{v['id']}_{cnt}", use_container_width=True):
                            if archivo_soporte is None:
                                st.warning("⚠️ Por favor adjunta la captura o archivo del comprobante antes de enviar.")
                            elif archivo_soporte.size > 5 * 1024 * 1024:
                                st.error("⚠️ El archivo supera el tamaño máximo permitido (5 MB). Por favor sube una captura más ligera.")
                            else:
                                with st.spinner("Subiendo soporte y notificando a cartera..."):
                                    nombre_original = getattr(archivo_soporte, "name", "") or "comprobante.jpg"
                                    tipo_mime = getattr(archivo_soporte, "type", None) or "image/jpeg"
                                    ext = os.path.splitext(nombre_original)[1].lower() or ".jpg"
                                    nombre_archivo = f"pago_v{v['id']}_c{cuota_obj['numero_cuota']}_{int(datetime.now().timestamp())}{ext}"
                                    supabase.storage.from_("comprobantes_clientes").upload(
                                        path=nombre_archivo,
                                        file=archivo_soporte.getvalue(),
                                        file_options={"content-type": tipo_mime, "upsert": "true"}
                                    )
                                    
                                    res_url = supabase.storage.from_("comprobantes_clientes").get_public_url(nombre_archivo)
                                    url_publica = res_url if isinstance(res_url, str) else res_url.public_url
                                    
                                    supabase.table("pagos").insert({
                                        "venta_id": v['id'],
                                        "fecha_pago": datetime.now().strftime("%Y-%m-%d"),
                                        "monto": monto_rep,
                                        "metodo_pago": f"{metodo_sel} (Cuota #{cuota_obj['numero_cuota']})",
                                        "comprobante": url_publica,
                                        "estado": "Pendiente",
                                        "sede_id": v.get('sede_id')
                                    }).execute()

                                    # Notificación inmediata por correo electrónico
                                    notificar_pago_por_correo(
                                        cliente_nombre=cli['nombre'],
                                        cliente_cedula=cli['cedula'],
                                        producto=v['producto'],
                                        cuota_num=cuota_obj['numero_cuota'],
                                        monto=monto_rep,
                                        metodo=metodo_sel,
                                        url_comprobante=url_publica
                                    )
                                    
                                    st.session_state[reset_key] += 1
                                    st.session_state[msg_exito_key] = "✅ ¡Comprobante enviado! Nuestro equipo de cartera validará el ingreso y actualizará tu saldo en breve."
                                    st.rerun()

st.divider()
st.markdown("<p style='text-align: center; color: #94a3b8; font-size: 11px;'>Acceso CJ&D Suministros © 2026 | Plataforma Segura de Consulta</p>", unsafe_allow_html=True)