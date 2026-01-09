import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta
import os
import time
import re

# --- CONFIGURACIÓN DE LA PÁGINA ---
st.set_page_config(page_title="Big Bites System", page_icon="🦁", layout="wide")

# ⚠️ PON AQUÍ TU LINK REAL DE LA APP (El que sale en el navegador al abrirla)
# Ejemplo: "https://big-bites-app.streamlit.app"
URL_APP = "https://bigbites.streamlit.app" 

# --- RUTAS DE ARCHIVOS ---
FILES = {
    "clientes": "db_clientes.csv",
    "historial": "db_historial.csv",
    "premios": "db_premios.csv",
    "usuarios": "db_usuarios.csv"
}

# --- INICIALIZACIÓN ---
def init_db():
    if not os.path.exists(FILES["clientes"]):
        pd.DataFrame(columns=[
            'Documento', 'Nombre', 'Telefono', 'Puntos', 'Estado', 
            'Legacy_Ultima_Visita', 'Legacy_Gasto', 'Legacy_Frecuencia',
            'Email', 'Sexo', 'Cumpleanos'
        ]).to_csv(FILES["clientes"], index=False)
        
    if not os.path.exists(FILES["historial"]):
        pd.DataFrame(columns=['Fecha', 'Documento', 'Tipo', 'Detalle', 'Valor', 'Puntos_Movimiento', 'Responsable']).to_csv(FILES["historial"], index=False)
    if not os.path.exists(FILES["premios"]):
        pd.DataFrame([{"Premio": "Postre Gratis", "Costo": 150}, {"Premio": "Bebida Importada", "Costo": 300}]).to_csv(FILES["premios"], index=False)
    if not os.path.exists(FILES["usuarios"]):
        pd.DataFrame([{"Usuario": "admin", "Clave": "admin123", "Rol": "Administrador"}, {"Usuario": "mesero", "Clave": "mesero1", "Rol": "Staff"}]).to_csv(FILES["usuarios"], index=False)

def cargar_data():
    st.session_state.db_clientes = pd.read_csv(FILES["clientes"], dtype=str)
    
    cols_nuevas = ['Email', 'Sexo', 'Cumpleanos']
    for col in cols_nuevas:
        if col not in st.session_state.db_clientes.columns: st.session_state.db_clientes[col] = ''

    for col in ['Legacy_Ultima_Visita', 'Legacy_Gasto', 'Legacy_Frecuencia']:
        if col not in st.session_state.db_clientes.columns:
            st.session_state.db_clientes[col] = 0 if 'Visita' not in col else None
            
    if 'Estado' not in st.session_state.db_clientes.columns: st.session_state.db_clientes['Estado'] = 'Activo'
    
    for col in ['Puntos', 'Legacy_Gasto', 'Legacy_Frecuencia']:
        st.session_state.db_clientes[col] = pd.to_numeric(st.session_state.db_clientes[col], errors='coerce').fillna(0)
    
    st.session_state.db_clientes['Documento'] = st.session_state.db_clientes['Documento'].astype(str).str.strip().str.replace('.0', '', regex=False)
    st.session_state.db_clientes['Nombre'] = st.session_state.db_clientes['Nombre'].astype(str).str.strip()
    
    for col in ['Telefono', 'Email', 'Sexo', 'Cumpleanos']:
        st.session_state.db_clientes[col] = st.session_state.db_clientes[col].fillna('')

    st.session_state.db_historial = pd.read_csv(FILES["historial"], dtype=str)
    st.session_state.db_historial['Fecha_DT'] = pd.to_datetime(st.session_state.db_historial['Fecha'], errors='coerce')
    st.session_state.db_historial['Puntos_Movimiento'] = pd.to_numeric(st.session_state.db_historial['Puntos_Movimiento'], errors='coerce').fillna(0)
    st.session_state.db_historial['Valor'] = pd.to_numeric(st.session_state.db_historial['Valor'], errors='coerce').fillna(0)

    st.session_state.db_premios = pd.read_csv(FILES["premios"])
    st.session_state.db_usuarios = pd.read_csv(FILES["usuarios"], dtype=str)

def guardar_data(tabla):
    if tabla == "clientes": st.session_state.db_clientes.to_csv(FILES["clientes"], index=False)
    if tabla == "historial": 
        df_save = st.session_state.db_historial.drop(columns=['Fecha_DT'], errors='ignore')
        df_save.to_csv(FILES["historial"], index=False)
    if tabla == "premios": st.session_state.db_premios.to_csv(FILES["premios"], index=False)
    if tabla == "usuarios": st.session_state.db_usuarios.to_csv(FILES["usuarios"], index=False)

if 'db_clientes' not in st.session_state:
    init_db()
    cargar_data()

if 'errores_carga' not in st.session_state: st.session_state.errores_carga = []
if 'modo_registro_cliente' not in st.session_state: st.session_state.modo_registro_cliente = False
if 'cooldown_manual' not in st.session_state: st.session_state.cooldown_manual = {}

# --- LÓGICA DE NEGOCIO ---
def login(user, password):
    df = st.session_state.db_usuarios
    usuario = df[(df['Usuario'] == user) & (df['Clave'] == password)]
    if not usuario.empty:
        st.session_state.usuario_actual = user
        st.session_state.rol_actual = usuario.iloc[0]['Rol']
        st.session_state.logged_in = True
        st.rerun()
    else:
        st.error("Datos incorrectos")

def logout():
    st.session_state.logged_in = False
    st.rerun()

def limpiar_moneda(valor):
    try:
        return float(str(valor).replace('$', '').replace(',', '').strip())
    except:
        return 0.0

def validar_datos_cliente(cliente_row):
    telefono = str(cliente_row['Telefono']).strip()
    email = str(cliente_row['Email']).strip()
    return len(telefono) > 6 and "@" in email

# --- IMPORTADORES ---
def importar_base_clientes(df):
    count_nuevos = 0; count_actualizados = 0
    errores_detectados = []
    
    cargar_data()
    existing_docs = set(st.session_state.db_clientes['Documento'].tolist())
    list_nuevos = []
    
    for i, row in df.iterrows():
        raw_doc = str(row.get('Documento', '')).strip().replace('.0', '')
        nombre = str(row.get('Nombre', 'Cliente Importado')).strip()
        
        if not raw_doc.isdigit():
            errores_detectados.append({
                'id_temp': f"L-ROW-{i}", 'Tipo': 'Base Clientes', 'Fila': i+2, 
                'Dato_Original': raw_doc, 'Nombre': nombre, 'Error': 'Documento con letras/símbolos',
                'Data_Completa': row.to_dict()
            })
            continue
            
        doc = raw_doc
        
        try:
            puntos = float(str(row.get('Puntos activos', 0)).replace(',',''))
            gasto = float(str(row.get('Gasto total', 0)).replace(',',''))
            visitas = int(float(str(row.get('Visitas', 0))))
            ultima_visita = pd.to_datetime(row.get('Última visita'), errors='coerce')
        except: continue
            
        if not doc: continue
        
        if doc not in existing_docs:
            nuevo = {
                'Documento': doc, 'Nombre': nombre, 'Telefono': '', 'Puntos': puntos, 'Estado': 'Activo', 
                'Legacy_Ultima_Visita': ultima_visita, 'Legacy_Gasto': gasto, 'Legacy_Frecuencia': visitas,
                'Email': '', 'Sexo': '', 'Cumpleanos': ''
            }
            list_nuevos.append(nuevo)
            existing_docs.add(doc)
            count_nuevos += 1
        else:
            mask = st.session_state.db_clientes['Documento'] == doc
            if mask.any():
                idx = st.session_state.db_clientes.index[mask][0]
                st.session_state.db_clientes.at[idx, 'Puntos'] = puntos
                st.session_state.db_clientes.at[idx, 'Legacy_Gasto'] = gasto
                st.session_state.db_clientes.at[idx, 'Legacy_Frecuencia'] = visitas
                st.session_state.db_clientes.at[idx, 'Legacy_Ultima_Visita'] = ultima_visita
                count_actualizados += 1
            
    if list_nuevos:
        st.session_state.db_clientes = pd.concat([st.session_state.db_clientes, pd.DataFrame(list_nuevos)], ignore_index=True)
    
    st.session_state.errores_carga.extend(errores_detectados)
    guardar_data("clientes")
    return count_nuevos, count_actualizados, errores_detectados

def importar_transacciones_reconciliadas(df):
    count_logs = 0
    nuevos_logs = []
    df.columns = df.columns.str.strip()
    delta_clientes = {} 
    errores_detectados = []
    
    for i, row in df.iterrows():
        try:
            raw_doc = str(row.get('Cedula', '')).strip().replace('.0', '')
            nombre = str(row.get('Cliente', 'Cliente Importado')).strip()
            
            if not raw_doc.isdigit():
                errores_detectados.append({
                    'id_temp': f"T-ROW-{i}", 'Tipo': 'Transacción', 'Fila': i+2, 
                    'Dato_Original': raw_doc, 'Nombre': nombre, 'Error': 'Cédula inválida',
                    'Data_Completa': row.to_dict()
                })
                continue
                
            doc = raw_doc
            fecha_str = str(row.get('Fecha', ''))
            hora_str = str(row.get('Hora', '00:00:00'))
            full_date = f"{fecha_str} {hora_str}".strip()
            fecha_dt = pd.to_datetime(full_date, errors='coerce')
            
            tipo_origen = str(row.get('Tipo', '')).strip().capitalize()
            monto = float(str(row.get('Monto', 0)).replace(',',''))
            puntos = int(float(str(row.get('Puntos', 0))))
            factura = str(row.get('Factura', ''))
            premio = str(row.get('Premio', ''))

            puntos_mov = 0
            tipo_interno = ''
            detalle = ''
            
            if tipo_origen == 'Acumulacion':
                puntos_mov = puntos
                tipo_interno = 'Carga Masiva'
                detalle = f"Legacy: {factura}"
            elif tipo_origen == 'Redencion':
                puntos_mov = -puntos
                tipo_interno = 'Canje'
                detalle = f"Legacy Canje: {premio}"
            elif tipo_origen in ['Vencimiento', 'Anulacion']:
                puntos_mov = -puntos
                tipo_interno = 'Vencimiento' if tipo_origen == 'Vencimiento' else 'Ajuste Legacy'
                detalle = f"{tipo_origen}"
            else: continue

            if doc not in delta_clientes: delta_clientes[doc] = {'delta': 0, 'min_date': fecha_dt, 'nombre': nombre}
            delta_clientes[doc]['delta'] += puntos_mov
            
            if not pd.isna(fecha_dt):
                if pd.isna(delta_clientes[doc]['min_date']) or fecha_dt < delta_clientes[doc]['min_date']:
                    delta_clientes[doc]['min_date'] = fecha_dt

            log = {'Fecha': full_date, 'Documento': doc, 'Tipo': tipo_interno, 'Detalle': detalle, 'Valor': monto, 'Puntos_Movimiento': puntos_mov, 'Responsable': 'Sistema Legacy'}
            nuevos_logs.append(log)
            count_logs += 1
        except: continue

    st.session_state.db_clientes['Documento'] = st.session_state.db_clientes['Documento'].astype(str).str.strip().str.replace('.0', '', regex=False)
    existing_docs = st.session_state.db_clientes.set_index('Documento')
    list_nuevos_clientes = []
    logs_saldo_inicial = []
    
    for doc, data in delta_clientes.items():
        delta = data['delta']
        fecha_corte = data['min_date']
        if pd.isna(fecha_corte): fecha_corte = datetime.now()
        fecha_inicial_str = (fecha_corte - timedelta(seconds=1)).strftime("%Y-%m-%d %H:%M:%S")

        if doc in existing_docs.index:
            idx = st.session_state.db_clientes.index[st.session_state.db_clientes['Documento'] == doc][0]
            saldo_final_real = st.session_state.db_clientes.at[idx, 'Puntos']
            saldo_inicial_calculado = saldo_final_real - delta
            
            if saldo_inicial_calculado != 0:
                log_init = {'Fecha': fecha_inicial_str, 'Documento': doc, 'Tipo': 'Saldo Anterior', 'Detalle': 'Saldo Corte 2024 (Reconciliación)', 'Valor': 0, 'Puntos_Movimiento': saldo_inicial_calculado, 'Responsable': 'Sistema'}
                logs_saldo_inicial.append(log_init)
        else:
            saldo_derivado = max(0, delta)
            nuevo_cli = {
                'Documento': doc, 'Nombre': data['nombre'], 'Telefono': '', 'Puntos': saldo_derivado, 'Estado': 'Activo', 
                'Legacy_Gasto': 0, 'Legacy_Frecuencia': 0, 'Legacy_Ultima_Visita': pd.NaT,
                'Email': '', 'Sexo': '', 'Cumpleanos': ''
            }
            list_nuevos_clientes.append(nuevo_cli)
            
            if delta < 0:
                saldo_inicial_necesario = -delta
                log_init = {'Fecha': fecha_inicial_str, 'Documento': doc, 'Tipo': 'Saldo Anterior', 'Detalle': 'Saldo Corte 2024 (Auto)', 'Valor': 0, 'Puntos_Movimiento': saldo_inicial_necesario, 'Responsable': 'Sistema'}
                logs_saldo_inicial.append(log_init)

    if nuevos_logs:
        df_l = pd.DataFrame(nuevos_logs)
        df_l['Fecha_DT'] = pd.to_datetime(df_l['Fecha'], errors='coerce')
        st.session_state.db_historial = pd.concat([st.session_state.db_historial, df_l], ignore_index=True)
    
    if logs_saldo_inicial:
        df_init = pd.DataFrame(logs_saldo_inicial)
        df_init['Fecha_DT'] = pd.to_datetime(df_init['Fecha'], errors='coerce')
        st.session_state.db_historial = pd.concat([st.session_state.db_historial, df_init], ignore_index=True)
        
    if list_nuevos_clientes:
        st.session_state.db_clientes = pd.concat([st.session_state.db_clientes, pd.DataFrame(list_nuevos_clientes)], ignore_index=True)

    st.session_state.errores_carga.extend(errores_detectados)
    guardar_data("historial")
    guardar_data("clientes")
    return count_logs, errores_detectados

def unificar_clientes(doc_origen, doc_destino):
    clientes = st.session_state.db_clientes
    idx_origen = clientes.index[clientes['Documento'] == doc_origen].tolist()
    idx_destino = clientes.index[clientes['Documento'] == doc_destino].tolist()
    if not idx_origen or not idx_destino: return False, "Documento no encontrado."
    i_o = idx_origen[0]; i_d = idx_destino[0]
    
    clientes.at[i_d, 'Puntos'] += clientes.at[i_o, 'Puntos']
    clientes.at[i_d, 'Legacy_Gasto'] += clientes.at[i_o, 'Legacy_Gasto']
    clientes.at[i_d, 'Legacy_Frecuencia'] += clientes.at[i_o, 'Legacy_Frecuencia']
    st.session_state.db_historial.loc[st.session_state.db_historial['Documento'] == doc_origen, 'Documento'] = doc_destino
    st.session_state.db_clientes = clientes.drop(i_o).reset_index(drop=True)
    guardar_data("clientes"); guardar_data("historial")
    return True, "Fusión exitosa."

# --- RFM & CÁLCULOS ---
def calcular_segmentos_avanzado():
    df_h = st.session_state.db_historial
    df_c = st.session_state.db_clientes.copy()
    ventas = df_h[df_h['Tipo'] == 'Carga Masiva'].copy()
    
    if ventas.empty:
        df_c['Ultima_Visita_Real'] = pd.to_datetime(df_c['Legacy_Ultima_Visita'], errors='coerce')
        df_c['Frecuencia_Total'] = df_c['Legacy_Frecuencia']
        df_full = df_c
    else:
        resumen = ventas.groupby('Documento').agg(
            Ultima_Visita_Real=('Fecha_DT', 'max'),
            Frecuencia_Total=('Fecha_DT', 'count'),
            Gasto_Total=('Valor', 'sum')
        ).reset_index()
        df_full = pd.merge(df_c, resumen, on='Documento', how='left')
    
    df_full.fillna({'Frecuencia_Total':0, 'Gasto_Total':0}, inplace=True)
    df_full['Legacy_Ultima_Visita'] = pd.to_datetime(df_full['Legacy_Ultima_Visita'], errors='coerce')
    
    def merge_dates(row):
        d1 = row.get('Ultima_Visita_Real', pd.NaT)
        d2 = row.get('Legacy_Ultima_Visita', pd.NaT)
        if pd.isna(d1) and pd.isna(d2): return pd.NaT
        if not pd.isna(d2) and d2.year < 2000: d2 = pd.NaT
        if pd.isna(d1): return d2
        if pd.isna(d2): return d1
        return max(d1, d2)
        
    df_full['Ultima_Visita_Final'] = df_full.apply(merge_dates, axis=1)

    hoy = datetime.now()
    def clasificar_cliente(row):
        if pd.isna(row['Ultima_Visita_Final']): return "⚪ Cliente Potencial"
        dias = (hoy - row['Ultima_Visita_Final']).days
        visitas = row['Frecuencia_Total']
        if visitas == 0: return "⚪ Cliente Potencial"
        if dias <= 60:
            if visitas == 1: return "🌟 Nuevo"
            elif visitas <= 4: return "📈 Leal en Potencia"
            elif visitas <= 9: return "🚀 Leal Frecuente"
            else: return "💎 Leal Campeón"
        elif dias <= 120:
            if visitas >= 5: return "⚠️ En Riesgo"
            else: return "💤 Dormido"
        else:
            if visitas >= 5: return "🛌 Leal Dormido"
            else: return "❌ Perdido"

    df_full['Segmento'] = df_full.apply(clasificar_cliente, axis=1)
    return df_full

def calcular_tendencias_segmentos(meses=5):
    df_h = st.session_state.db_historial
    if df_h.empty: return pd.DataFrame()
    
    df_h['Fecha_DT'] = pd.to_datetime(df_h['Fecha_DT'])
    hoy = datetime.now()
    fechas_corte = []
    for i in range(meses):
        mes_target = hoy.replace(day=1) - timedelta(days=30*i)
        ultimo_dia = (mes_target.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        fechas_corte.append(ultimo_dia)
    
    fechas_corte = sorted(fechas_corte)
    tendencia = []
    
    base_clientes = st.session_state.db_clientes.set_index('Documento')[['Legacy_Ultima_Visita', 'Legacy_Frecuencia']]
    base_clientes['Legacy_Ultima_Visita'] = pd.to_datetime(base_clientes['Legacy_Ultima_Visita'], errors='coerce')
    base_clientes['Legacy_Frecuencia'] = pd.to_numeric(base_clientes['Legacy_Frecuencia'], errors='coerce').fillna(0)

    for corte in fechas_corte:
        hist_corte = df_h[df_h['Fecha_DT'] <= corte]
        if not hist_corte.empty:
            resumen = hist_corte[hist_corte['Tipo'] == 'Carga Masiva'].groupby('Documento').agg(
                Ultima_Visita=('Fecha_DT', 'max'),
                Frecuencia=('Fecha_DT', 'count')
            )
        else:
            resumen = pd.DataFrame(columns=['Ultima_Visita', 'Frecuencia'])
            
        df_temp = base_clientes.join(resumen, how='left')
        df_temp['Frecuencia'] = df_temp['Frecuencia'].fillna(0)
        df_temp['Freq_Total'] = df_temp['Frecuencia'] + df_temp['Legacy_Frecuencia']
        
        def max_date_row(r):
            d1 = r['Ultima_Visita']
            d2 = r['Legacy_Ultima_Visita']
            if pd.isna(d1) and pd.isna(d2): return pd.NaT
            if not pd.isna(d2) and d2.year < 2000: d2 = pd.NaT
            if pd.isna(d1): return d2
            if pd.isna(d2): return d1
            if d1 > corte: return d2 
            return max(d1, d2)

        df_temp['Ultima_Real'] = df_temp.apply(max_date_row, axis=1)
        df_temp['Dias_Ausente'] = (corte - df_temp['Ultima_Real']).dt.days
        
        leales = len(df_temp[(df_temp['Dias_Ausente'] <= 60) & (df_temp['Freq_Total'] >= 2)])
        perdidos = len(df_temp[(df_temp['Dias_Ausente'] > 120) & (df_temp['Freq_Total'] > 0)])
        
        tendencia.append({'Mes_Str': corte.strftime("%Y-%m"), 'Leales': leales, 'Perdidos': perdidos})
    
    df_tendencia = pd.DataFrame(tendencia)
    if not df_tendencia.empty:
        df_tendencia['Delta_Leales'] = df_tendencia['Leales'].diff().fillna(0)
        df_tendencia['Delta_Perdidos'] = df_tendencia['Perdidos'].diff().fillna(0)
    
    return df_tendencia

def procesar_carga_masiva(df):
    nuevos = 0; puntos_totales = 0
    errores = []
    
    for i, row in df.iterrows():
        raw_doc = str(row.get('Documento Cliente', '')).strip().replace('.0', '')
        
        if not raw_doc.isdigit():
            errores.append({
                'id_temp': f"V-ROW-{i}", 'Tipo': 'Venta Diaria', 'Fila': i+2, 
                'Dato_Original': raw_doc, 'Nombre': str(row.get('Nombre Cliente', '')), 'Error': 'Doc con letras',
                'Data_Completa': row.to_dict()
            })
            continue
            
        doc = raw_doc
        nombre = str(row.get('Nombre Cliente', '')).strip()
        
        monto_venta = 0.0
        if 'Venta' in df.columns: monto_venta = limpiar_moneda(row.get('Venta', 0))
        elif 'Total' in df.columns: monto_venta = limpiar_moneda(row.get('Total', 0))
        
        factura = str(row.get('Factura', 'Sin Fac'))
        fecha_real_str = str(row.get('Fecha', '')).strip()
        if len(fecha_real_str) < 5: fecha_real_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        
        ignorar_nombres = ['INDETERMINADO', 'RAPPI', 'MOSTRADOR', 'DOMICILIO']
        es_invalido = any(x in nombre.upper() for x in ignorar_nombres)
        
        if not es_invalido:
            puntos = int(monto_venta / 1000)
            if puntos > 0:
                idx = st.session_state.db_clientes.index[st.session_state.db_clientes['Documento'] == doc].tolist()
                if not idx:
                    # CLIENTE NUEVO INCOMPLETO
                    nuevo = {
                        'Documento': doc, 'Nombre': nombre, 'Telefono': '', 'Puntos': puntos, 'Estado': 'Activo', 
                        'Legacy_Gasto':0, 'Legacy_Frecuencia':0, 'Email': '', 'Sexo': '', 'Cumpleanos': ''
                    }
                    st.session_state.db_clientes = pd.concat([st.session_state.db_clientes, pd.DataFrame([nuevo])], ignore_index=True)
                    nuevos += 1
                else:
                    st.session_state.db_clientes.at[idx[0], 'Puntos'] += puntos
                
                log = {'Fecha': fecha_real_str, 'Documento': doc, 'Tipo': 'Carga Masiva', 'Detalle': f"Fac: {factura}", 'Valor': monto_venta, 'Puntos_Movimiento': puntos, 'Responsable': st.session_state.usuario_actual}
                log_df = pd.DataFrame([log]); log_df['Fecha_DT'] = pd.to_datetime(log['Fecha'])
                st.session_state.db_historial = pd.concat([st.session_state.db_historial, log_df], ignore_index=True)
                puntos_totales += puntos
        else:
            log = {'Fecha': fecha_real_str, 'Documento': 'VENTA_GENERAL', 'Tipo': 'Venta General', 'Detalle': f"Venta {nombre}", 'Valor': monto_venta, 'Puntos_Movimiento': 0, 'Responsable': 'Sistema'}
            log_df = pd.DataFrame([log]); log_df['Fecha_DT'] = pd.to_datetime(log['Fecha'])
            st.session_state.db_historial = pd.concat([st.session_state.db_historial, log_df], ignore_index=True)
            
    st.session_state.errores_carga.extend(errores)
    guardar_data("clientes"); guardar_data("historial")
    return nuevos, puntos_totales, errores

# --- UTILS GRÁFICOS ---
def crear_minigrafico_barras(df, x_col, y_col, color_barra="#0083B8"):
    meses_es = {'01':'Ene','02':'Feb','03':'Mar','04':'Abr','05':'May','06':'Jun','07':'Jul','08':'Ago','09':'Sep','10':'Oct','11':'Nov','12':'Dic'}
    try: df['Mes_Label'] = df[x_col].apply(lambda x: meses_es.get(str(x).split('-')[1], x))
    except: df['Mes_Label'] = df[x_col]

    fig = px.bar(df, x='Mes_Label', y=y_col, text_auto=True)
    fig.update_traces(marker_color=color_barra, textfont_size=12, textposition='outside', cliponaxis=False)
    fig.update_layout(showlegend=False, margin=dict(l=0, r=0, t=15, b=0), height=120, 
                      xaxis=dict(visible=True, title=None, tickfont=dict(size=10, color='gray'), showgrid=False),
                      yaxis=dict(visible=False, showgrid=False),
                      paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', dragmode=False)
    return fig

def crear_grafico_cambio(df, x_col, y_col):
    meses_es = {'01':'Ene','02':'Feb','03':'Mar','04':'Abr','05':'May','06':'Jun','07':'Jul','08':'Ago','09':'Sep','10':'Oct','11':'Nov','12':'Dic'}
    try: df['Mes_Label'] = df[x_col].apply(lambda x: meses_es.get(str(x).split('-')[1], x))
    except: df['Mes_Label'] = df[x_col]
    
    df['Color'] = df[y_col].apply(lambda x: '#00C853' if x >= 0 else '#D50000')
    
    fig = px.bar(df, x='Mes_Label', y=y_col, text_auto=True)
    fig.update_traces(marker_color=df['Color'], textfont_size=12, textposition='outside', cliponaxis=False)
    fig.update_layout(showlegend=False, margin=dict(l=0, r=0, t=15, b=0), height=120, 
                      xaxis=dict(visible=True, title=None, tickfont=dict(size=10, color='gray'), showgrid=False),
                      yaxis=dict(visible=False, showgrid=False),
                      paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', dragmode=False)
    return fig

# --- VISTAS ---
def vista_registro_publico():
    st.title("🦁 Únete a Big Bites Club")
    st.write("Acumula puntos y gana premios deliciosos.")
    
    st.markdown("---")
    
    with st.expander("📜 Ver Política de Tratamiento de Datos Personales (Habeas Data)"):
        st.markdown("""
        **AUTORIZACIÓN PARA EL TRATAMIENTO DE DATOS PERSONALES**
        
        De conformidad con la Ley 1581 de 2012 y el Decreto 1377 de 2013, autorizo de manera libre, previa, expresa e informada a **Big Bites** (en adelante "El Responsable"), para recolectar, almacenar, usar, circular y suprimir mis datos personales.
        
        **Finalidades del Tratamiento:**
        1.  Gestión del programa de fidelización y acumulación de puntos.
        2.  Envío de información comercial, publicitaria, promocional y de ofertas a través de canales como: WhatsApp, correo electrónico y mensajes de texto (SMS).
        3.  Realización de encuestas de satisfacción y estudios de mercado.
        4.  Transferencia de datos a proveedores tecnológicos encargados de la administración de la plataforma de lealtad.
        
        **Derechos del Titular:**
        Como titular de los datos, tengo derecho a conocer, actualizar, rectificar y suprimir mi información personal, así como a revocar la presente autorización en cualquier momento, enviando una solicitud a los canales de atención de Big Bites.
        """)
    
    with st.form("form_publico", clear_on_submit=True):
        st.subheader("1. Identificación")
        c1, c2 = st.columns(2)
        doc = c1.text_input("Número de Cédula (Sin dígito de verificación) *", placeholder="Solo números")
        tel = c2.text_input("Número de Celular (WhatsApp) *", placeholder="Ej: 3001234567")
        
        st.subheader("2. Datos Personales")
        nom = st.text_input("Nombre Completo *")
        
        st.write("Correo Electrónico *")
        col_user, col_domain = st.columns([2, 1])
        mail_user = col_user.text_input("Usuario (Ej: pepito.perez)", placeholder="No escribas @ ni dominio")
        mail_domain = col_domain.selectbox("Dominio", ["@gmail.com", "@hotmail.com", "@outlook.com", "@yahoo.com", "@icloud.com"])
        
        c3, c4 = st.columns(2)
        sexo = c3.selectbox("Sexo *", ["Mujer", "Hombre", "Prefiero no decir"])
        cumple = c4.date_input("Fecha de Cumpleaños *", min_value=datetime(1940,1,1), max_value=datetime.now())
        
        st.write("*Campos Obligatorios")
        acepta_terminos = st.checkbox("He leído y acepto la Política de Tratamiento de Datos Personales *")
        
        if st.form_submit_button("¡Registrarme Ahora!", type="primary", use_container_width=True):
            errores = []
            if not acepta_terminos: errores.append("⚠️ Debes aceptar la Política de Tratamiento de Datos para continuar.")
            if not doc or not tel or not nom or not mail_user: errores.append("⚠️ Faltan datos obligatorios.")
            if not doc.isdigit(): errores.append("⚠️ La cédula debe contener SOLO números.")
            if not tel.isdigit(): errores.append("⚠️ El celular debe contener SOLO números.")
            if "@" in mail_user: errores.append("⚠️ En la casilla 'Usuario' NO pongas el @. Elígelo de la lista.")
            if not re.match(r"^[a-zA-Z0-9._-]+$", mail_user): errores.append("⚠️ El usuario del correo tiene caracteres inválidos.")

            if errores:
                for e in errores: st.error(e)
            else:
                email_full = f"{mail_user}{mail_domain}".lower()
                cargar_data()
                mask = st.session_state.db_clientes['Documento'] == doc
                if mask.any():
                    idx = st.session_state.db_clientes.index[mask][0]
                    st.session_state.db_clientes.at[idx, 'Nombre'] = nom
                    st.session_state.db_clientes.at[idx, 'Telefono'] = tel
                    st.session_state.db_clientes.at[idx, 'Email'] = email_full
                    st.session_state.db_clientes.at[idx, 'Sexo'] = sexo
                    st.session_state.db_clientes.at[idx, 'Cumpleanos'] = str(cumple)
                    msg = "¡Tus datos han sido actualizados exitosamente!"
                else:
                    nuevo = {'Documento': doc, 'Nombre': nom, 'Telefono': tel, 'Puntos': 0, 'Estado': 'Activo', 'Legacy_Gasto':0, 'Legacy_Frecuencia':0, 'Email': email_full, 'Sexo': sexo, 'Cumpleanos': str(cumple)}
                    st.session_state.db_clientes = pd.concat([st.session_state.db_clientes, pd.DataFrame([nuevo])], ignore_index=True)
                    msg = "¡Bienvenido a la Familia Big Bites!"
                guardar_data("clientes")
                st.success(msg)
                st.balloons()
                time.sleep(2)

def vista_login():
    st.markdown("<h1 style='text-align: center;'>🦁 Big Bites System</h1>", unsafe_allow_html=True)
    st.write("")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("👤 CAJERO", use_container_width=True, type="secondary"):
            st.session_state.usuario_actual = "Cajero Dev"
            st.session_state.rol_actual = "Staff"
            st.session_state.logged_in = True
            st.rerun()
    with c2:
        if st.button("🛠️ ADMINISTRADOR", use_container_width=True, type="primary"):
            st.session_state.usuario_actual = "Admin Dev"
            st.session_state.rol_actual = "Administrador"
            st.session_state.logged_in = True
            st.rerun()

def vista_staff():
    if st.session_state.modo_registro_cliente:
        vista_registro_publico()
        if st.button("⬅️ Volver a Caja"):
            st.session_state.modo_registro_cliente = False
            st.rerun()
        return

    st.sidebar.title(f"Hola, {st.session_state.usuario_actual}")
    st.sidebar.success("Modo CAJA")
    if st.sidebar.button("📝 Registrar Cliente"):
        st.session_state.modo_registro_cliente = True
        st.rerun()
    
    st.sidebar.markdown("---")
    st.sidebar.write("**🔗 Link para Clientes:**")
    st.sidebar.code(f"{URL_APP}/?page=registro", language="text")
    st.sidebar.caption("Copia y envía este link por WhatsApp.")

    if st.sidebar.button("Salir"): logout()
    
    st.header("🦁 Atención al Cliente")
    col_search, col_btn = st.columns([3, 1])
    cedula_input = col_search.text_input("Ingrese Cédula del Cliente:", placeholder="Ej: 10457...")
    cliente_encontrado = None
    
    if cedula_input:
        mask = st.session_state.db_clientes['Documento'] == cedula_input.strip()
        if mask.any():
            cliente_encontrado = st.session_state.db_clientes[mask].iloc[0]
        else:
            st.error(f"⚠️ Cédula {cedula_input} no encontrada en el sistema.")
            if st.button("Registrar Nuevo Cliente"):
                st.session_state.modo_registro_cliente = True
                st.rerun()
    
    if cliente_encontrado is not None:
        cliente = cliente_encontrado
        if cliente.get('Estado') == 'Bloqueado': st.error("⛔ CLIENTE BLOQUEADO"); return

        st.success("✅ Cliente Validado")
        
        st.info(f"""
        **👤 {cliente['Nombre']}** 🆔 {cliente['Documento']}  
        📞 {cliente['Telefono']}  |  📧 {cliente['Email']}  |  🎂 {cliente['Cumpleanos']}
        """)
        
        with st.expander("✏️ Editar Datos del Cliente"):
            with st.form(key=f"edit_{cliente['Documento']}"):
                c_nom = st.text_input("Nombre Completo", value=cliente['Nombre'])
                c1, c2 = st.columns(2)
                c_tel = c1.text_input("Celular (WhatsApp)", value=cliente['Telefono'])
                
                email_actual = str(cliente['Email'])
                user_val = ""
                dom_idx = 0
                dominios = ["@gmail.com", "@hotmail.com", "@outlook.com", "@yahoo.com", "@icloud.com"]
                if "@" in email_actual:
                    parts = email_actual.split("@")
                    user_val = parts[0]
                    dom_part = "@" + parts[1]
                    if dom_part in dominios: dom_idx = dominios.index(dom_part)
                
                col_u, col_d = st.columns([2, 1])
                mail_user = col_u.text_input("Usuario Correo", value=user_val, placeholder="sin @")
                mail_dom = col_d.selectbox("Dominio", dominios, index=dom_idx)
                
                c3, c4 = st.columns(2)
                sex_idx = 0
                sexos = ["Mujer", "Hombre", "Prefiero no decir"]
                if cliente['Sexo'] in sexos: sex_idx = sexos.index(cliente['Sexo'])
                c_sex = c3.selectbox("Sexo", sexos, index=sex_idx)
                
                try: fecha_val = datetime.strptime(str(cliente['Cumpleanos']), "%Y-%m-%d")
                except: fecha_val = datetime(2000, 1, 1)
                c_cumple = c4.date_input("Cumpleaños", value=fecha_val, min_value=datetime(1940,1,1), max_value=datetime.now())

                if st.form_submit_button("Guardar Cambios"):
                    idx = st.session_state.db_clientes.index[st.session_state.db_clientes['Documento'] == cliente['Documento']][0]
                    st.session_state.db_clientes.at[idx, 'Nombre'] = c_nom
                    st.session_state.db_clientes.at[idx, 'Telefono'] = c_tel
                    st.session_state.db_clientes.at[idx, 'Email'] = f"{mail_user}{mail_dom}"
                    st.session_state.db_clientes.at[idx, 'Sexo'] = c_sex
                    st.session_state.db_clientes.at[idx, 'Cumpleanos'] = str(c_cumple)
                    guardar_data("clientes")
                    st.success("Guardado"); time.sleep(1); st.rerun()

        st.metric("💎 Puntos Disponibles", cliente['Puntos'])
        
        datos_completos = validar_datos_cliente(cliente)
        
        st.write("### 🎁 Canjear Premio")
        if datos_completos:
            premios = st.session_state.db_premios[st.session_state.db_premios['Costo'] <= cliente['Puntos']]
            if not premios.empty:
                col_p1, col_p2 = st.columns([3, 1])
                sel = col_p1.selectbox("Seleccionar Premio:", premios['Premio'])
                costo = premios[premios['Premio'] == sel]['Costo'].values[0]
                if col_p2.button(f"Canjear (-{costo})"):
                    idx = st.session_state.db_clientes.index[st.session_state.db_clientes['Documento'] == cliente['Documento']][0]
                    st.session_state.db_clientes.at[idx, 'Puntos'] -= costo
                    log = {'Fecha': datetime.now().strftime("%Y-%m-%d %H:%M"), 'Documento': cliente['Documento'], 'Tipo': 'Canje', 'Detalle': f"Canje: {sel}", 'Valor': 0, 'Puntos_Movimiento': -costo, 'Responsable': st.session_state.usuario_actual}
                    log_df = pd.DataFrame([log]); log_df['Fecha_DT'] = pd.to_datetime(log['Fecha'])
                    st.session_state.db_historial = pd.concat([st.session_state.db_historial, log_df], ignore_index=True)
                    guardar_data("clientes"); guardar_data("historial")
                    st.success("¡Canje Exitoso!"); time.sleep(1); st.rerun()
            else: st.info("Puntos insuficientes para canjear premios.")
        else: st.error("⚠️ FALTAN DATOS DE CONTACTO. Actualiza el Teléfono y el Email para poder redimir.")

        st.markdown("---")
        st.write("### 📜 Historial")
        hist = st.session_state.db_historial[st.session_state.db_historial['Documento'] == cliente['Documento']]
        if not hist.empty:
            hist_show = hist.sort_values('Fecha_DT', ascending=False)[['Fecha', 'Tipo', 'Detalle', 'Valor', 'Puntos_Movimiento']].copy()
            hist_show.columns = ['Fecha', 'Tipo', 'Detalle', 'Valor ($)', 'Puntos']
            st.dataframe(hist_show, use_container_width=True, height=300, hide_index=True, column_config={"Valor ($)": st.column_config.NumberColumn(format="$%d"), "Puntos": st.column_config.NumberColumn(format="%d")})
        else: st.caption("Sin historial.")

def vista_admin():
    st.sidebar.title("ADMIN CRM 🦁")
    menu = st.sidebar.radio("Menú:", ["📊 Dashboard", "👥 Base Clientes", "📥 Cargar Ventas", "📢 Audiencias", "⚙️ Configuración", "🔐 Usuarios"])
    if st.sidebar.button("Salir"): logout()

    if menu == "📊 Dashboard":
        st.title("Tablero de Mando")
        tab_clientes, tab_ventas = st.tabs(["👤 Clientes", "💰 Ventas & KPIs"])
        
        with tab_clientes:
            st.subheader("Estado de la Base de Clientes")
            with st.spinner("Calculando tendencias históricas..."):
                df_tendencias = calcular_tendencias_segmentos(meses=5)
                total_actual = len(st.session_state.db_clientes)
                
                hoy = datetime.now()
                mes_actual_str = hoy.strftime("%Y-%m")
                
                df_h = st.session_state.db_historial
                if not df_h.empty:
                    primeros = df_h.groupby('Documento')['Fecha_DT'].min().reset_index()
                    primeros['Mes_Str'] = primeros['Fecha_DT'].dt.strftime("%Y-%m")
                    nuevos_mes = len(primeros[primeros['Mes_Str'] == mes_actual_str])
                    
                    tendencia_nuevos = primeros.groupby('Mes_Str').size().reset_index(name='Cantidad')
                    tendencia_nuevos = tendencia_nuevos.sort_values('Mes_Str').tail(5)
                    
                    df_h['Mes_Str'] = df_h['Fecha_DT'].dt.strftime("%Y-%m")
                    activos_mes = df_h.groupby('Mes_Str')['Documento'].nunique().reset_index(name='Cantidad')
                    activos_mes = activos_mes.sort_values('Mes_Str').tail(5)
                else:
                    nuevos_mes = 0
                    tendencia_nuevos = pd.DataFrame()
                    activos_mes = pd.DataFrame()

            c1, c2 = st.columns(2)
            with c1:
                st.metric("👥 Clientes Totales", f"{total_actual:,.0f}")
                st.caption("Clientes Únicos que han visitado (por mes)")
                if not activos_mes.empty:
                    st.plotly_chart(crear_minigrafico_barras(activos_mes, 'Mes_Str', 'Cantidad', '#00C853'), use_container_width=True)
                else: st.info("Sin datos.")
            
            with c2:
                st.metric(f"🌟 Nuevos este mes", f"{nuevos_mes:,.0f}")
                st.caption("Nuevos Registros (por mes)")
                if not tendencia_nuevos.empty:
                    st.plotly_chart(crear_minigrafico_barras(tendencia_nuevos, 'Mes_Str', 'Cantidad', '#2962FF'), use_container_width=True)
                else: st.info("Sin datos.")

            st.divider()
            st.subheader("Salud de la Lealtad")
            
            if not df_tendencias.empty:
                l1, l2 = st.columns(2)
                ultimo_dato = df_tendencias.iloc[-1]
                with l1:
                    st.metric("💎 Clientes Leales (Total)", f"{ultimo_dato['Leales']:,.0f}")
                    st.caption("Cambio Neto de Leales (Ganados vs Perdidos)")
                    st.plotly_chart(crear_grafico_cambio(df_tendencias, 'Mes_Str', 'Delta_Leales'), use_container_width=True)
                with l2:
                    st.metric("❌ Clientes Perdidos (Total)", f"{ultimo_dato['Perdidos']:,.0f}")
                    st.caption("Variación de Clientes Perdidos")
                    st.plotly_chart(crear_grafico_cambio(df_tendencias, 'Mes_Str', 'Delta_Perdidos'), use_container_width=True)
            else: st.info("Necesitas más historia.")

        with tab_ventas:
            col_filtros_1, col_filtros_2 = st.columns([2, 1])
            with col_filtros_1:
                tipo_rango = st.radio("Período:", ["Este Mes", "3 Meses", "6 Meses", "Rango Personalizado"], horizontal=True)
            with col_filtros_2:
                agrupacion = st.selectbox("Agrupar ventas por:", ["Día", "Semana", "Mes"])

            hoy = datetime.now()
            fecha_inicio = hoy; fecha_fin = hoy
            if tipo_rango == "Este Mes": fecha_inicio = hoy.replace(day=1)
            elif tipo_rango == "3 Meses": fecha_inicio = hoy - timedelta(days=90)
            elif tipo_rango == "6 Meses": fecha_inicio = hoy - timedelta(days=180)
            elif tipo_rango == "Rango Personalizado":
                c1, c2 = st.columns(2)
                fi = c1.date_input("Inicio", value=hoy-timedelta(days=30))
                ff = c2.date_input("Fin", value=hoy)
                fecha_inicio = datetime.combine(fi, datetime.min.time())
                fecha_fin = datetime.combine(ff, datetime.max.time())

            df_h = st.session_state.db_historial.copy()
            if not df_h.empty:
                mask = (df_h['Fecha_DT'] >= fecha_inicio) & (df_h['Fecha_DT'] <= fecha_fin)
                df_filtrado = df_h.loc[mask]
                
                venta = df_filtrado[df_filtrado['Tipo'] == 'Carga Masiva']['Valor'].sum()
                txs = len(df_filtrado[df_filtrado['Tipo'] == 'Carga Masiva'])
                ticket = venta / txs if txs > 0 else 0
                
                k1, k2, k3 = st.columns(3)
                k1.metric("Venta Periodo", f"${venta:,.0f}")
                k2.metric("Transacciones", txs)
                k3.metric("Ticket Promedio", f"${ticket:,.0f}")
                
                st.subheader("Evolución de Ventas")
                
                if agrupacion == "Día":
                    df_filtrado['Fecha_Grp'] = df_filtrado['Fecha_DT'].dt.date
                    label_x = "Fecha"
                elif agrupacion == "Semana":
                    df_filtrado['Fecha_Grp'] = df_filtrado['Fecha_DT'].dt.to_period('W').apply(lambda r: r.start_time)
                    label_x = "Semana del"
                elif agrupacion == "Mes":
                    df_filtrado['Fecha_Grp'] = df_filtrado['Fecha_DT'].dt.strftime('%Y-%m')
                    label_x = "Mes"

                grafico = df_filtrado[df_filtrado['Tipo'] == 'Carga Masiva'].groupby('Fecha_Grp')['Valor'].sum().reset_index()
                
                fig = px.bar(grafico, x='Fecha_Grp', y='Valor', 
                             color_discrete_sequence=['#0083B8'],
                             labels={'Fecha_Grp': label_x, 'Valor': 'Venta ($)'})
                fig.update_layout(xaxis_title=None, showlegend=False)
                st.plotly_chart(fig, use_container_width=True)
                
            else: st.info("Sin datos históricos.")

    elif menu == "👥 Base Clientes":
        st.header("Gestión de Clientes (Vista 360)")
        df_seg = calcular_segmentos_avanzado()
        col_search, col_seg_filter = st.columns([2,1])
        q = col_search.text_input("🔍 Buscar en Base de Datos")
        f_seg = col_seg_filter.multiselect("Filtrar por Segmento", df_seg['Segmento'].unique())
        df_view = df_seg.copy()
        if q: df_view = df_view[df_view['Documento'].str.contains(q) | df_view['Nombre'].str.contains(q, case=False)]
        if f_seg: df_view = df_view[df_view['Segmento'].isin(f_seg)]
        st.dataframe(df_view[['Documento', 'Nombre', 'Puntos', 'Segmento', 'Ultima_Visita_Final', 'Gasto_Total', 'Frecuencia_Total', 'Email']], use_container_width=True, hide_index=True, column_config={"Gasto_Total": st.column_config.NumberColumn("Gasto Histórico", format="$%d"), "Ultima_Visita_Final": st.column_config.DatetimeColumn("Última Visita", format="D MMM YYYY")})

    elif menu == "📥 Cargar Ventas":
        st.header("Carga Masiva")
        f = st.file_uploader("Archivo Excel/CSV", type=['csv', 'xlsx'])
        if f and st.button("Procesar"):
            try:
                df = pd.read_csv(f) if f.name.endswith('.csv') else pd.read_excel(f)
                n, p, err = procesar_carga_masiva(df)
                if err: st.warning(f"Errores: {len(err)}. Revisa en Configuración > Bitácora.")
                st.success(f"Procesado con éxito. {n} nuevos. {p} puntos.")
            except Exception as e: st.error(f"Error: {e}")

    elif menu == "📢 Audiencias":
        st.header("Audiencias")
        df_seg = calcular_segmentos_avanzado()
        sel = st.selectbox("Segmento:", sorted(df_seg['Segmento'].unique().tolist()))
        aud = df_seg[df_seg['Segmento'] == sel]
        st.info(f"{len(aud)} clientes.")
        if not aud.empty:
            st.dataframe(aud[['Nombre', 'Telefono', 'Ultima_Visita_Final', 'Gasto_Total']], use_container_width=True)
            csv = aud.to_csv(index=False).encode('utf-8')
            st.download_button("Descargar CSV", csv, f"Audiencia_{sel}.csv", "text/csv")

    elif menu == "⚙️ Configuración":
        st.header("Ajustes")
        tab1, tab2, tab3, tab4 = st.tabs(["Premios", "Unificar", "Importación Masiva", "🚨 Bitácora de Errores"])
        with tab1:
            e_p = st.data_editor(st.session_state.db_premios, num_rows="dynamic")
            if st.button("Guardar"): st.session_state.db_premios = e_p; guardar_data("premios")
        with tab2:
            st.write("Unificar Duplicados")
            c1 = st.text_input("Origen"); c2 = st.text_input("Destino")
            if st.button("Fusionar"): 
                ok, msg = unificar_clientes(c1, c2)
                if ok: st.success(msg)
                else: st.error(msg)
        with tab3:
            st.subheader("Carga de Bases Legacy")
            c_cli, c_trans = st.columns(2)
            with c_cli:
                st.write("**1. Archivo CLIENTS (Saldos)**")
                f_l = st.file_uploader("CLIENTS.csv", type=['csv'])
                if f_l and st.button("Paso 1: Importar Clientes"): 
                    df_l = pd.read_csv(f_l)
                    n, a, err = importar_base_clientes(df_l)
                    if err: st.warning(f"Errores enviados a Bitácora.")
                    st.success(f"{n} Nuevos | {a} Saldos Actualizados")
            with c_trans:
                st.write("**2. Archivo TRANSACTIONS (Reconciliación)**")
                f_t = st.file_uploader("TRANSACTIONS.csv", type=['csv'])
                if f_t and st.button("Paso 2: Importar & Reconciliar"): 
                    df_t = pd.read_csv(f_t)
                    logs, errs = importar_transacciones_reconciliadas(df_t)
                    if errs: st.warning(f"Errores enviados a Bitácora.")
                    st.success(f"¡Reconciliación completa! {logs} movimientos procesados.")
        
        with tab4:
            st.subheader("🛠️ Corrección de Errores")
            if st.session_state.errores_carga:
                st.write(f"Hay {len(st.session_state.errores_carga)} registros en cuarentena.")
                opciones_error = [f"{e['id_temp']} - {e['Error']} ({e['Dato_Original']})" for e in st.session_state.errores_carga]
                seleccion = st.selectbox("Selecciona un error:", opciones_error)
                idx_sel = opciones_error.index(seleccion)
                error_data = st.session_state.errores_carga[idx_sel]
                raw_data = error_data['Data_Completa']
                with st.form("form_correccion"):
                    col_fix1, col_fix2 = st.columns(2)
                    val_doc = raw_data.get('Documento', raw_data.get('Cedula', raw_data.get('Documento Cliente', '')))
                    val_nom = raw_data.get('Nombre', raw_data.get('Cliente', raw_data.get('Nombre Cliente', '')))
                    new_doc = col_fix1.text_input("Documento (Corregir aquí)", value=str(val_doc))
                    new_nom = col_fix2.text_input("Nombre", value=str(val_nom))
                    if st.form_submit_button("✅ Guardar y Procesar"):
                        if new_doc.isdigit():
                            nuevo = {'Documento': new_doc, 'Nombre': new_nom, 'Telefono': new_doc, 'Puntos': 0, 'Estado': 'Activo', 'Legacy_Gasto': 0, 'Legacy_Frecuencia': 0, 'Email': '', 'Sexo': '', 'Cumpleanos': ''}
                            if 'Puntos activos' in raw_data:
                                try: nuevo['Puntos'] = float(str(raw_data['Puntos activos']).replace(',',''))
                                except: pass
                            st.session_state.db_clientes = pd.concat([st.session_state.db_clientes, pd.DataFrame([nuevo])], ignore_index=True)
                            guardar_data("clientes")
                            st.session_state.errores_carga.pop(idx_sel)
                            st.success("¡Registro corregido!"); time.sleep(1); st.rerun()
                        else: st.error("El documento sigue teniendo letras.")
            else: st.info("🎉 No hay errores pendientes.")

    elif menu == "🔐 Usuarios":
        st.header("Usuarios")
        with st.expander("Crear Usuario"):
            with st.form("new_user"):
                c1, c2, c3 = st.columns(3)
                u = c1.text_input("User"); p = c2.text_input("Pass"); r = c3.selectbox("Rol", ["Staff", "Administrador"])
                if st.form_submit_button("Crear"):
                    st.session_state.db_usuarios = pd.concat([st.session_state.db_usuarios, pd.DataFrame([{"Usuario": u, "Clave": p, "Rol": r}])], ignore_index=True)
                    guardar_data("usuarios"); st.success("Creado"); st.rerun()
        st.data_editor(st.session_state.db_usuarios, num_rows="dynamic")

# --- APP ROUTING ---
query_params = st.query_params
if query_params.get("page") == "registro":
    vista_registro_publico()
else:
    if 'logged_in' not in st.session_state: st.session_state.logged_in = False
    if not st.session_state.logged_in: vista_login()
    else:
        if st.session_state.rol_actual == "Administrador": vista_admin()
        else: vista_staff()
