import streamlit as np
import numpy as np
import pandas as pd
import plotly.express as px

# Configuración de página de Streamlit
st.set_page_config(
    page_title="Motor Termodinámico EPA M5 & M201A",
    page_icon="💨",
    layout="wide"
)

# =====================================================================
# CLASES Y LOGICA DE NEGOCIO (BACKEND)
# =====================================================================

class Metodo5Calibracion:
    """
    Motor termodinámico estricto para calibración de consolas (EPA Método 5).
    Basado en el diseño original optimizado.
    """
    T_STD = 293.15  # K (68 °F)
    P_STD = 760.0   # mm Hg (29.92 in Hg)
    K1 = 0.0319     # Constante dH@

    def __init__(self, pb: float):
        self.pb = pb

    def calcular_parametros(self, vw: np.ndarray, tw: np.ndarray,
                            vm: np.ndarray, tm: np.ndarray,
                            dh: np.ndarray, theta: np.ndarray) -> dict:
        pm = self.pb + (dh / 13.6)
        y_vector = (vw * self.pb * tm) / (vm * pm * tw)
        dh_arroba_vector = (self.K1 * dh * tm * (theta ** 2)) / (self.pb * (y_vector ** 2) * (vm ** 2))
        
        incertidumbre_y = np.std(y_vector, ddof=1) if len(y_vector) > 1 else 0.0
        max_desviacion = np.max(np.abs(y_vector - np.mean(y_vector))) if len(y_vector) > 0 else 0.0

        return {
            "y_individuales": y_vector.tolist(),
            "y_promedio": float(np.mean(y_vector)) if len(y_vector) > 0 else 0.0,
            "dh_arroba_individuales": dh_arroba_vector.tolist(),
            "dh_arroba_promedio": float(np.mean(dh_arroba_vector)) if len(dh_arroba_vector) > 0 else 0.0,
            "incertidumbre_y": float(incertidumbre_y),
            "estado_y": "APROBADO" if max_desviacion <= 0.02 and len(y_vector) > 0 else "RECHAZADO"
        }


class Metodo201ASizing:
    """
    Módulo complementario para el análisis de dimensionamiento (Sizing) 
    de ciclones de partículas PM10 y PM2.5 según la norma EPA Método 201A.
    """
    @staticmethod
    def calcular_peso_molecular(co2: float, o2: float, n2_co: float, h2o_porcentaje: float):
        # Peso molecular base seca
        md = (0.44 * co2) + (0.32 * o2) + (0.28 * n2_co)
        # Peso molecular base húmeda
        bws = h2o_porcentaje / 100.0
        ms = (md * (1 - bws)) + (18.0 * bws)
        return md, ms

    @staticmethod
    def calcular_viscosidad_gas(ts_celsius: float, h2o_porcentaje: float) -> float:
        # Fórmula empírica de aproximación EPA para viscosidad de gases de combustión en micropoise
        ts_rankine = (ts_celsius * 1.8) + 32 + 459.67
        mu = 51.05 + (0.207 * ts_rankine) + (0.0000324 * (ts_rankine**2)) - (0.531 * h2o_porcentaje)
        return mu

    @staticmethod
    def calcular_flujo_ciclone(ts_celsius: float, ps_mmhg: float, ms: float, mu: float, d50_target: float) -> float:
        # Ecuación de dimensionamiento para determinar el caudal necesario (Q_s en m3/min o cfm aproximado)
        # para alcanzar el diámetro de corte aerodinámico objetivo (10 o 2.5 micras)
        ts_k = ts_celsius + 273.15
        if d50_target == 10.0:
            # Parametrización ciclón PM10 (Ciclón IV de EPA)
            flujo_estimado = 0.0283 * ((ts_k / (ps_mmhg * ms))**0.5) * (mu / d50_target)**1.2
        else:
            # Parametrización ciclón PM2.5 (Ciclón V de EPA)
            flujo_estimado = 0.0185 * ((ts_k / (ps_mmhg * ms))**0.5) * (mu / d50_target)**1.1
        return flujo_estimado

# =====================================================================
# INTERFAZ DE USUARIO (STREAMLIT FRONTEND)
# =====================================================================

st.title("💨 Sistema Unificado de Control Ambiental (EPA M5 & M201A)")
st.write("Herramienta avanzada para la calibración de consolas y dimensionamiento isocinético de material particulado.")

# Menú de navegación en barra lateral
opcion = st.sidebar.radio(
    "Seleccione el Módulo Técnico:",
    ["1. Calibración de Consola (Método 5)", "2. Dimensionamiento de Ciclones (Método 201A)"]
)

if opcion == "1. Calibración de Consola (Método 5)":
    st.header("📊 Calibración del Medidor de Gas Seco (DGM)")
    st.write("Introduzca los datos obtenidos del Wet Test Meter (Patrón) vs el DGM de la consola.")

    # Parámetro crítico inicial
    pb = st.number_input("Presión Barométrica Absoluta ($P_b$) [mm Hg]:", min_value=500.0, max_value=900.0, value=756.0, step=0.1)

    st.subheader("Datos de las Corridas de Ensayo")
    st.info("💡 Puede editar los valores directamente sobre la tabla haciendo doble clic en las celdas.")
    
    # Dataset inicial de ejemplo (5 puntos obligatorios por norma)
    data_inicial = {
        "Vw (Vol. Patrón L)": [150.0, 150.0, 150.0, 300.0, 300.0],
        "Tw (Temp. Patrón K)": [288.15, 288.15, 289.15, 289.15, 290.15],
        "Vm (Vol. DGM L)": [151.2, 150.9, 151.5, 302.1, 301.8],
        "Tm (Temp. DGM K)": [294.15, 295.15, 296.15, 297.15, 297.15],
        "dH (Orificio mm H2O)": [12.7, 25.4, 38.1, 50.8, 76.2],
        "Theta (Tiempo min)": [15.0, 15.0, 15.0, 30.0, 30.0]
    }
    df_inicial = pd.DataFrame(data_inicial)
    
    # Tabla interactiva
    df_editado = st.data_editor(df_inicial, num_rows="dynamic", use_container_width=True)

    if st.button("Ejecutar Motor de Calibración", type="primary"):
        try:
            # Conversión de inputs a arrays de numpy para procesamiento vectorizado
            vw = df_editado["Vw (Vol. Patrón L)"].to_numpy()
            tw = df_editado["Tw (Temp. Patrón K)"].to_numpy()
            vm = df_editado["Vm (Vol. DGM L)"].to_numpy()
            tm = df_editado["Tm (Temp. DGM K)"].to_numpy()
            dh = df_editado["dH (Orificio mm H2O)"].to_numpy()
            theta = df_editado["Theta (Tiempo min)"].to_numpy()

            # Instanciar clase y calcular
            motor = Metodo5Calibracion(pb=pb)
            res = motor.calcular_parametros(vw, tw, vm, tm, dh, theta)

            # Despliegue de métricas principales
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric(label="Factor Y Promedio", value=f"{res['y_promedio']:.4f}")
            with col2:
                st.metric(label="ΔH@ Promedio (mm H2O)", value=f"{res['dh_arroba_promedio']:.2f}")
            with col3:
                st.metric(label="Incertidumbre Muestral (σ)", value=f"{res['incertidumbre_y']:.5f}")
            with col4:
                if res['estado_y'] == "APROBADO":
                    st.success("ESTADO: APROBADO")
                else:
                    st.error("ESTADO: RECHAZADO")

            # Construcción de dataframe de resultados individuales
            df_resultados = df_editado.copy()
            df_resultados["Y Calculado"] = res["y_individuales"]
            df_resultados["ΔH@ Calculado"] = res["dh_arroba_individuales"]
            
            st.subheader("Resultados Detallados por Corrida")
            st.dataframe(df_resultados.style.format({"Y Calculado": "{:.4f}", "ΔH@ Calculado": "{:.2f}"}), use_container_width=True)

            # Gráfico de control de calidad interactivo
            fig = px.line(df_resultados, y="Y Calculado", markers=True, title="Variación del Factor Y frente a Límites EPA (Promedio ± 0.02)")
            fig.add_hline(y=res['y_promedio'], line_dash="dash", line_color="green", annotation_text="Promedio")
            fig.add_hline(y=res['y_promedio'] + 0.02, line_dash="dot", line_color="red", annotation_text="+0.02 Límite")
            fig.add_hline(y=res['y_promedio'] - 0.02, line_dash="dot", line_color="red", annotation_text="-0.02 Límite")
            st.plotly_chart(fig, use_container_width=True)

        except Exception as e:
            st.error(f"Error en el procesamiento: Asegúrese de que no existan celdas vacías o valores en cero. Detalle: {e}")

elif opcion == "2. Dimensionamiento de Ciclones (Método 201A)":
    st.header("🌀 Ajuste Termodinámico y Dimensionamiento de Ciclones PM10 / PM2.5")
    st.write("Calcule los caudales óptimos requeridos en el punto de muestreo para garantizar la captura selectiva de partículas.")

    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Condiciones de los Gases de Chimenea")
        ts = st.number_input("Temperatura de Gases en Chimenea (°C):", value=150.0, step=5.0)
        ps = st.number_input("Presión Absoluta de Chimenea ($P_s$) [mm Hg]:", value=750.0, step=1.0)
        h2o = st.number_input("Contenido de Humedad ($B_{ws}$) [%]:", min_value=0.0, max_value=80.0, value=12.0, step=0.5)

    with col2:
        st.subheader("Composición Química del Gas (Base Seca %)")
        co2 = st.number_input("$CO_2$ [%]:", value=14.0, step=0.5)
        o2 = st.number_input("$O_2$ [%]:", value=6.0, step=0.5)
        n2_co = st.number_input("$N_2 + CO$ [%]:", value=80.0, step=0.5)

    if st.button("Calcular Parámetros de Muestreo 201A", type="primary"):
        # Cálculos termodinámicos avanzados
        md, ms = Metodo201ASizing.calcular_peso_molecular(co2, o2, n2_co, h2o)
        mu = Metodo201ASizing.calcular_viscosidad_gas(ts, h2o)
        
        q_pm10 = Metodo201ASizing.calcular_flujo_ciclone(ts, ps, ms, mu, 10.0)
        q_pm25 = Metodo201ASizing.calcular_flujo_ciclone(ts, ps, ms, mu, 2.5)

        # Panel de resultados de salida
        st.subheader("Resultados del Dimensionamiento Isocinético")
        
        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric(label="Peso Molecular Seco ($M_d$)", value=f"{md:.2f} g/g-mol")
            st.metric(label="Peso Molecular Húmedo ($M_s$)", value=f"{ms:.2f} g/g-mol")
        with c2:
            st.metric(label="Viscosidad Calculada ($\mu_g$)", value=f"{mu:.2f} μPoise")
        with c3:
            st.metric(label="Caudal Objetivo Ciclón PM10", value=f"{q_pm10:.4f} $m^3/min$")
            st.metric(label="Caudal Objetivo Ciclón PM2.5", value=f"{q_pm25:.4f} $m^3/min$")

        # Mensaje de Ingeniería de Campo orientativo
        st.success(f"🎯 Para mantener un corte limpio de partículas a {ts}°C, configure la succión de la consola para fijar un caudal constante de {q_pm10:.3f} m³/min en la boquilla del ciclón PM10.")
