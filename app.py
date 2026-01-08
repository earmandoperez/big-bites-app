import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta
import os
import time

# --- CONFIGURACIÓN DE LA PÁGINA ---
st.set_page_config(page_title="Big Bites CRM Pro", page_icon="🦁", layout="wide")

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
        pd.DataFrame(columns=['Documento', 'Nombre', 'Telefono', 'Puntos', 'Estado', 
                              'Legacy_Ultima_Visita', 'Legacy_Gasto', 'Legacy_Frecuencia']).to_csv(FILES["clientes"], index=False)
    if not os.path.exists(FILES["historial"]):
        pd.DataFrame(columns=['Fecha', 'Documento', 'Tipo', 'Detalle', 'Valor', 'Puntos_Movimiento', 'Responsable']).to_csv(FILES["historial"], index=False)
    if not os.path.exists(FILES["premios"]):
        pd.DataFrame([{"Premio": "Postre Gratis", "Costo": 150}, {"Premio": "Bebida Importada", "Costo": 300}]).to_csv(FILES["premios"], index=False)
    if not os.path.exists(FILES["usuarios"]):
        pd.DataFrame([{"Usuario": "admin", "Clave": "admin123", "Rol": "Administrador"}, {"Usuario": "mesero", "Clave": "mesero1", "Rol": "Staff"}]).to_csv(FILES["usuarios"], index=False)

def cargar_data():
    st.session_state.db_clientes = pd.read_csv(FILES["clientes"], dtype=str)
    # Auto-Reparación columnas
    for col in ['Legacy_Ultima_Visita', 'Legacy_Gasto', 'Legacy_Frecuencia']:
        if col not in st.session_state.db_clientes.columns:
            st.session_state.db_clientes[col] = 0 if 'Visita' not in col else None
    if 'Estado' not in st.session_state.db_clientes.columns: st.session_state.db_clientes['Estado'] = 'Activo'
    
    # Conversiones numéricas
    for col in ['Puntos', 'Legacy_Gasto', 'Legacy_Frecuencia']:
        st.session_state.db_clientes[col] = pd.to_numeric(st.session_state.db_clientes[col], errors='coerce').fillna(0)
    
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

# --- IMPORTADOR 1: CLIENTES (LA VERDAD DEL SALDO FINAL) ---
def importar_base_clientes(df):
    count_nuevos = 0; count_actualizados = 0
    
    existing_docs = set(st.session_state.db_clientes['Documento'].tolist())
    list_nuevos = []
    
    for i, row in df.iterrows():
        doc = str(row.get('Documento', '')).strip().replace('.0', '')
        nombre = str(row.get('Nombre', 'Cliente Importado')).strip()
        
        try:
            puntos = float(str(row.get('Puntos activos', 0)).replace(',',''))
            gasto = float(str(row.get('Gasto total', 0)).replace(',',''))
            visitas = int(float(str(row.get('Visitas', 0))))
            ultima_visita = pd.to_datetime(row.get('Última visita'), errors='coerce')
        except: continue
            
        if not doc or doc == 'nan': continue
        
        if doc not in existing_docs:
            nuevo = {'Documento': doc, 'Nombre': nombre, 'Telefono': '', 'Puntos': puntos, 'Estado': 'Activo', 'Legacy_Ultima_Visita': ultima_visita, 'Legacy_Gasto': gasto, 'Legacy_Frecuencia': visitas}
            list_nuevos.append(nuevo)
            existing_docs.add(doc)
            count_nuevos += 1
        else:
            idx = st.session_state.db_clientes.index[st.session_state.db_clientes['Documento'] == doc][0]
            st.session_state.db_clientes.at[idx, 'Puntos'] = puntos
            st.session_state.db_clientes.at[idx, 'Legacy_Gasto'] = gasto
            st.session_state.db_clientes.at[idx, 'Legacy_Frecuencia'] = visitas
            st.session_state.db_clientes.at[idx, 'Legacy_Ultima_Visita'] = ultima_visita
            count_actualizados += 1
            
    if list_nuevos:
        st.session_state.db_clientes = pd.concat([st.session_state.db_clientes, pd.DataFrame(list_nuevos)], ignore_index=True)
        
    guardar_data("clientes")
    return count_nuevos, count_actualizados

# --- IMPORTADOR 2: TRANSACCIONES + RECONCILIACIÓN ---
def importar_transacciones_reconciliadas(df):
    count_logs = 0
    nuevos_logs = []
    df.columns = df.columns.str.strip()
    delta_clientes = {} 
    
    for i, row in df.iterrows():
        try:
            doc = str(row.get('Cedula', '')).strip().replace('.0', '')
            if not doc or doc == 'nan': continue
            
            nombre = str(row.get('Cliente', 'Cliente Importado')).strip()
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
            nuevo_cli = {'Documento': doc, 'Nombre': data['nombre'], 'Telefono': '', 'Puntos': saldo_derivado, 'Estado': 'Activo', 'Legacy_Gasto': 0, 'Legacy_Frecuencia': 0, 'Legacy_Ultima_Visita': pd.NaT}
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

    guardar_data("historial")
    guardar_data("clientes")
    return count_logs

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

# --- RFM ---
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

def procesar_carga_masiva(df):
    nuevos = 0; puntos_totales = 0
    ignorar_docs = ['222222222222-2', '0', 'nan', '-', '']; ignorar_nombres = ['INDETERMINADO', 'RAPPI', 'MOSTRADOR', 'DOMICILIO']
    for i, row in df.iterrows():
        doc = str(row.get('Documento Cliente', '')).strip().replace('.0', ''); nombre = str(row.get('Nombre Cliente', '')).strip()
        factura = str(row.get('Factura', 'Sin Fac')); monto = limpiar_moneda(row.get('Total', 0))
        fecha_archivo = str(row.get('Fecha', '')).strip()
        fecha_real_str = fecha_archivo if len(fecha_archivo) > 5 else datetime.now().strftime("%Y-%m-%d %H:%M")
        es_invalido = (doc in ignorar_docs) or any(x in nombre.upper() for x in ignorar_nombres)
        
        if not es_invalido:
            puntos = int(monto / 1000)
            if puntos > 0:
                idx = st.session_state.db_clientes.index[st.session_state.db_clientes['Documento'] == doc].tolist()
                if not idx:
                    nuevo = {'Documento': doc, 'Nombre': nombre, 'Telefono': doc, 'Puntos': puntos, 'Estado': 'Activo', 'Legacy_Gasto':0, 'Legacy_Frecuencia':0}
                    st.session_state.db_clientes = pd.concat([st.session_state.db_clientes, pd.DataFrame([nuevo])], ignore_index=True)
                    nuevos += 1
                else:
                    st.session_state.db_clientes.at[idx[0], 'Puntos'] += puntos
                log = {'Fecha': fecha_real_str, 'Documento': doc, 'Tipo': 'Carga Masiva', 'Detalle': f"Fac: {factura}", 'Valor': monto, 'Puntos_Movimiento': puntos, 'Responsable': st.session_state.usuario_actual}
                log_df = pd.DataFrame([log]); log_df['Fecha_DT'] = pd.to_datetime(log['Fecha'])
                st.session_state.db_historial = pd.concat([st.session_state.db_historial, log_df], ignore_index=True)
                puntos_totales += puntos
        else:
            log = {'Fecha': fecha_real_str, 'Documento': 'VENTA_GENERAL', 'Tipo': 'Venta General', 'Detalle': f"Venta {nombre}", 'Valor': monto, 'Puntos_Movimiento': 0, 'Responsable': 'Sistema'}
            log_df = pd.DataFrame([log]); log_df['Fecha_DT'] = pd.to_datetime(log['Fecha'])
            st.session_state.db_historial = pd.concat([st.session_state.db_historial, log_df], ignore_index=True)
    guardar_data("clientes"); guardar_data("historial")
    return nuevos, puntos_totales

# --- VISTAS ---
def vista_login():
    col1, col2, col3 = st.columns([1,1,1])
    with col2:
        st.title("🦁 Big Bites Access")
        st.markdown("---")
        u = st.text_input("Usuario")
        p = st.text_input("Clave", type="password")
        if st.button("Entrar", type="primary", use_container_width=True): login(u, p)

def vista_staff():
    st.sidebar.title(f"Hola, {st.session_state.usuario_actual}")
    st.sidebar.success("Modo CAJA")
    if st.sidebar.button("Salir"): logout()
    
    st.header("🦁 Atención al Cliente")
    busqueda = st.text_input("Buscar Cliente (Cédula o Nombre):")
    
    if busqueda:
        mask = st.session_state.db_clientes['Documento'].str.contains(busqueda, na=False) | st.session_state.db_clientes['Nombre'].str.contains(busqueda, case=False, na=False)
        resultados = st.session_state.db_clientes[mask]
        
        if not resultados.empty:
            cliente = resultados.iloc[0]
            if cliente.get('Estado') == 'Bloqueado': 
                st.error("⛔ CLIENTE BLOQUEADO")
                return

            # --- Panel Superior: Info y Canje ---
            col1, col2 = st.columns(2)
            with col1:
                st.subheader(cliente['Nombre'])
                st.metric("Puntos Disponibles", cliente['Puntos'])
                st.caption(f"Doc: {cliente['Documento']}")
            
            with col2:
                premios = st.session_state.db_premios[st.session_state.db_premios['Costo'] <= cliente['Puntos']]
                if not premios.empty:
                    st.write("### 🎁 Canjear Premio")
                    sel = st.selectbox("Seleccionar:", premios['Premio'])
                    costo = premios[premios['Premio'] == sel]['Costo'].values[0]
                    if st.button(f"Canjear (-{costo})"):
                        idx = st.session_state.db_clientes.index[st.session_state.db_clientes['Documento'] == cliente['Documento']][0]
                        st.session_state.db_clientes.at[idx, 'Puntos'] -= costo
                        
                        log = {
                            'Fecha': datetime.now().strftime("%Y-%m-%d %H:%M"),
                            'Documento': cliente['Documento'],
                            'Tipo': 'Canje',
                            'Detalle': f"Canje: {sel}",
                            'Valor': 0,
                            'Puntos_Movimiento': -costo,
                            'Responsable': st.session_state.usuario_actual
                        }
                        log_df = pd.DataFrame([log])
                        log_df['Fecha_DT'] = pd.to_datetime(log['Fecha'])
                        st.session_state.db_historial = pd.concat([st.session_state.db_historial, log_df], ignore_index=True)
                        guardar_data("clientes")
                        guardar_data("historial")
                        st.success("¡Canje Exitoso!")
                        time.sleep(1)
                        st.rerun()
                else:
                    st.info("Puntos insuficientes para premios.")

            # --- Panel Inferior: Historial Completo Scrollable ---
            st.markdown("---")
            st.write("### 📜 Historial de Movimientos")
            
            # Filtrar historial del cliente
            hist = st.session_state.db_historial[st.session_state.db_historial['Documento'] == cliente['Documento']]
            
            if not hist.empty:
                # Ordenar por fecha descendente (lo más nuevo arriba)
                hist = hist.sort_values('Fecha_DT', ascending=False)
                
                # Seleccionar y renombrar columnas para mostrar
                hist_show = hist[['Fecha', 'Tipo', 'Detalle', 'Valor', 'Puntos_Movimiento']].copy()
                hist_show.columns = ['Fecha', 'Tipo', 'Detalle', 'Valor ($)', 'Puntos']
                
                # Formato de columnas (Moneda y Enteros)
                st.dataframe(
                    hist_show, 
                    use_container_width=True, 
                    height=300, # Altura fija para hacer scroll
                    hide_index=True,
                    column_config={
                        "Valor ($)": st.column_config.NumberColumn(format="$%d"),
                        "Puntos": st.column_config.NumberColumn(format="%d")
                    }
                )
            else:
                st.caption("No hay movimientos registrados para este cliente.")

def vista_admin():
    st.sidebar.title("ADMIN CRM 🦁")
    menu = st.sidebar.radio("Menú:", ["📊 Dashboard", "📥 Cargar Ventas", "📢 Audiencias", "⚙️ Configuración", "🔐 Usuarios"])
    if st.sidebar.button("Salir"): logout()

    if menu == "📊 Dashboard":
        st.title("Tablero de Mando")
        col_f1, col_f2 = st.columns([2, 1])
        with col_f1:
            filtro_tiempo = st.radio("Período:", ["Este Mes", "3 Meses", "6 Meses", "12 Meses", "Todo"], horizontal=True)
        
        df_h = st.session_state.db_historial.copy()
        if 'Fecha_DT' not in df_h.columns or df_h.empty: st.info("Sin datos históricos."); return

        hoy = datetime.now()
        fecha_inicio = hoy
        if filtro_tiempo == "Este Mes": fecha_inicio = hoy.replace(day=1)
        elif filtro_tiempo == "3 Meses": fecha_inicio = hoy - timedelta(days=90)
        elif filtro_tiempo == "6 Meses": fecha_inicio = hoy - timedelta(days=180)
        elif filtro_tiempo == "12 Meses": fecha_inicio = hoy - timedelta(days=365)
        elif filtro_tiempo == "Todo": fecha_inicio = pd.to_datetime("2000-01-01")
        
        df_filtrado = df_h[df_h['Fecha_DT'] >= fecha_inicio]
        
        venta_asociada = df_filtrado[df_filtrado['Tipo'] == 'Carga Masiva']['Valor'].sum()
        num_transacciones = len(df_filtrado[df_filtrado['Tipo'] == 'Carga Masiva'])
        ticket_promedio = venta_asociada / num_transacciones if num_transacciones > 0 else 0
        puntos_emitidos = df_filtrado[df_filtrado['Puntos_Movimiento'] > 0]['Puntos_Movimiento'].sum()
        puntos_redimidos = abs(df_filtrado[df_filtrado['Tipo'] == 'Canje']['Puntos_Movimiento'].sum())
        tasa_redencion = (puntos_redimidos / puntos_emitidos * 100) if puntos_emitidos > 0 else 0
        
        st.markdown("### 📈 Rendimiento")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Venta Asociada", f"${venta_asociada:,.0f}")
        k2.metric("Transacciones", f"{num_transacciones}")
        k3.metric("Ticket Promedio", f"${ticket_promedio:,.0f}")
        k4.metric("Tasa de Redención", f"{tasa_redencion:.1f}%")
        
        st.markdown("---")
        
        col_graph, col_seg = st.columns([2, 1])
        with col_graph:
            st.subheader("Evolución de Venta")
            if not df_filtrado.empty:
                df_filtrado['Periodo'] = df_filtrado['Fecha_DT'].dt.date
                grafico = df_filtrado[df_filtrado['Tipo'] == 'Carga Masiva'].groupby('Periodo')['Valor'].sum().reset_index()
                fig = px.bar(grafico, x='Periodo', y='Valor', color_discrete_sequence=['#2E86C1'])
                st.plotly_chart(fig, use_container_width=True)
            else: st.info("Sin datos.")

        with col_seg:
            st.subheader("Distribución")
            df_seg = calcular_segmentos_avanzado()
            conteo = df_seg['Segmento'].value_counts().reset_index()
            conteo.columns = ['Segmento', 'Cantidad']
            colores = {
                "💎 Leal Campeón": "#00C853", "🚀 Leal Frecuente": "#64DD17", "📈 Leal en Potencia": "#AEEA00", 
                "🌟 Nuevo": "#0091EA", "⚠️ En Riesgo": "#FFAB00", "💤 Dormido": "#FFD600", 
                "🛌 Leal Dormido": "#D50000", "❌ Perdido": "#616161", "⚪ Cliente Potencial": "#E0E0E0"
            }
            fig_pie = px.pie(conteo, values='Cantidad', names='Segmento', color='Segmento', hole=0.4, color_discrete_map=colores)
            st.plotly_chart(fig_pie, use_container_width=True)

        st.markdown("### 📝 Transacciones")
        if not df_filtrado.empty:
            st.dataframe(df_filtrado[['Fecha', 'Documento', 'Tipo', 'Detalle', 'Valor', 'Puntos_Movimiento']].sort_values('Fecha', ascending=False), use_container_width=True, hide_index=True)

    elif menu == "📥 Cargar Ventas":
        st.header("Carga Masiva")
        f = st.file_uploader("Archivo Excel/CSV", type=['csv', 'xlsx'])
        if f and st.button("Procesar"):
            try:
                df = pd.read_csv(f) if f.name.endswith('.csv') else pd.read_excel(f)
                n, p = procesar_carga_masiva(df)
                st.success(f"Procesado. {n} nuevos. {p} puntos.")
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
        tab1, tab2, tab3 = st.tabs(["Premios", "Unificar", "Importación Masiva"])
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
            st.info("⚠️ ORDEN IMPORTANTE: 1. Clientes (Saldo Real) -> 2. Transacciones (Historia)")
            
            c_cli, c_trans = st.columns(2)
            with c_cli:
                st.write("**1. Archivo CLIENTS (Saldos)**")
                f_l = st.file_uploader("CLIENTS.csv", type=['csv'])
                if f_l and st.button("Paso 1: Importar Clientes"): 
                    df_l = pd.read_csv(f_l)
                    n, a = importar_base_clientes(df_l)
                    st.success(f"{n} Nuevos | {a} Saldos Actualizados")
            with c_trans:
                st.write("**2. Archivo TRANSACTIONS (Reconciliación)**")
                f_t = st.file_uploader("TRANSACTIONS.csv", type=['csv'])
                if f_t and st.button("Paso 2: Importar & Reconciliar"): 
                    df_t = pd.read_csv(f_t)
                    logs = importar_transacciones_reconciliadas(df_t)
                    st.success(f"¡Reconciliación completa! {logs} movimientos procesados.")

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

if 'logged_in' not in st.session_state: st.session_state.logged_in = False
if not st.session_state.logged_in: vista_login()
else:
    if st.session_state.rol_actual == "Administrador": vista_admin()
    else: vista_staff()