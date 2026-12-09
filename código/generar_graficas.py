import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os
RUTA_BASE = os.path.dirname(os.path.abspath(__file__))

# Estilo limpio para publicación académica
plt.rcParams.update({
    "font.family": "serif",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
})

# 1. Cargar datos y seleccionar los 6 campeones con la lógica exacta del dashboard
df = pd.read_csv(os.path.join(RUTA_BASE, "proyectos_db.metricas_unificadas.csv"))
NOMBRES = {
    "SKL_A_Ligera": "Base",
    "SKL_B_Intermedia": "Balanceado",
    "SKL_C_Profunda": "Alta Precisión",
    "PT_D_Ligera": "Base",
    "PT_E_Intermedia": "Balanceado",
    "PT_F_Profunda": "Alta Precisión",
}
df["Perfil"] = df["Modelo"].map(NOMBRES).fillna(df["Modelo"])

col_mae = "MAE (Magnitud)"
col_rmse = "RMSE (Magnitud)"
col_e = "Energia entrenamiento (Wh)"
col_t = "Tiempo entrenamiento (s)"

campeones = []
for nivel in ["PUBLICO", "EMPRESARIAL"]:
    sub = df[df["nivel_acceso"] == nivel].copy()
    sub["Puntaje_Global"] = (
        sub["R2"].rank(ascending=False) * 1.5
        + sub[col_mae].rank(ascending=True) * 1.5
        + sub[col_t].rank(ascending=True) * 1.0
        + sub[col_e].rank(ascending=True) * 1.0
    )
    campeones.append(sub[sub["Perfil"] == "Base"].sort_values([col_e, col_t]).iloc[0])
    campeones.append(sub[sub["Perfil"] == "Balanceado"].sort_values("Puntaje_Global").iloc[0])
    campeones.append(sub[sub["Perfil"] == "Alta Precisión"].sort_values(["R2", col_mae], ascending=[False, True]).iloc[0])

df_c = pd.DataFrame(campeones).reset_index(drop=True)
df_c["Etiqueta"] = np.where(df_c["Framework"] == "Scikit-Learn", "SKL ", "PT ") + df_c["Perfil"]

# ---------------------------------------------------------
# FIGURA 1: Trade-off Green AI (Energía Fit vs R2)
# ---------------------------------------------------------
fig, ax = plt.subplots(figsize=(8.5, 5))
colores_fw = {"Scikit-Learn": "#0284C7", "PyTorch": "#EA580C"}

# Todas las corridas de fondo
for fw, grp in df.groupby("Framework"):
    ax.scatter(grp[col_e], grp["R2"], color=colores_fw[fw], alpha=0.22, s=35, label=f"Corridas {fw}")

# Campeones resaltados
for _, row in df_c.iterrows():
    fw = row["Framework"]
    ax.scatter(row[col_e], row["R2"], color=colores_fw[fw], edgecolor="black", linewidth=1.2, s=110, zorder=5)
    offset_y = 0.012 if row["Perfil"] != "Base" else -0.022
    ax.annotate(
        row["Etiqueta"],
        (row[col_e], row["R2"]),
        xytext=(6, offset_y * 400),
        textcoords="offset points",
        fontsize=9,
        fontweight="bold",
        color="#111827",
    )

ax.set_xlabel("Energía de entrenamiento (Wh)")
ax.set_ylabel("Coeficiente de determinación ($R^2$)")
ax.set_title("Frontera de eficiencia Green AI: Precisión ($R^2$) vs. Consumo Energético")
ax.legend(frameon=True, facecolor="white", loc="lower right")
plt.tight_layout()
plt.savefig("fig1_tradeoff_green_ai.png", dpi=300)
plt.close()

# ---------------------------------------------------------
# FIGURA 2: Error (MAE / RMSE) y Tiempo de Entrenamiento
# ---------------------------------------------------------
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.5))
x = np.arange(len(df_c))
w = 0.36

ax1.bar(x - w/2, df_c[col_mae], w, label="MAE (grados)", color="#0284C7")
ax1.bar(x + w/2, df_c[col_rmse], w, label="RMSE (grados)", color="#38BDF8")
ax1.set_xticks(x)
ax1.set_xticklabels(df_c["Etiqueta"], rotation=25, ha="right", fontsize=9)
ax1.set_ylabel("Error en magnitud (grados)")
ax1.set_title("A) Error predictivo por campeón")
ax1.legend()

bar_colors = [colores_fw[fw] for fw in df_c["Framework"]]
bars = ax2.bar(x, df_c[col_t], color=bar_colors, width=0.55)
ax2.set_xticks(x)
ax2.set_xticklabels(df_c["Etiqueta"], rotation=25, ha="right", fontsize=9)
ax2.set_ylabel("Tiempo de entrenamiento (s)")
ax2.set_title("B) Costo temporal de entrenamiento")
for b in bars:
    h = b.get_height()
    ax2.text(b.get_x() + b.get_width()/2, h + 6, f"{h:.1f}s", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

plt.tight_layout()
plt.savefig("fig2_error_y_tiempo.png", dpi=300)
plt.close()

# ---------------------------------------------------------
# FIGURA 3: Proyección Anual Serverless vs Contenedor 24/7
# ---------------------------------------------------------
escenarios = [
    "Serverless\nPúblico (SKL)",
    "Contenedor 24/7\nPúblico (SKL)",
    "Contenedor 24/7\nEmpresarial (PyTorch)",
]
opex = [413, 30122, 140295]
agua = [259, 18934, 88186]
colores_esc = ["#16A34A", "#F59E0B", "#DC2626"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.3))

b1 = ax1.bar(escenarios, opex, color=colores_esc, width=0.52)
ax1.set_ylabel("Costo eléctrico anual — OPEX (MXN)")
ax1.set_title("A) Impacto financiero anual (38 nodos, clima cálido)")
for b in b1:
    h = b.get_height()
    ax1.text(b.get_x() + b.get_width()/2, h + 2500, f"${h:,.0f}", ha="center", va="bottom", fontsize=9.5, fontweight="bold")

b2 = ax2.bar(escenarios, agua, color=colores_esc, width=0.52)
ax2.set_ylabel("Huella hídrica anual (Litros/año)")
ax2.set_title("B) Consumo de agua por enfriamiento (WUE = 2.2 L/kWh)")
for b in b2:
    h = b.get_height()
    ax2.text(b.get_x() + b.get_width()/2, h + 1600, f"{h:,.0f} L", ha="center", va="bottom", fontsize=9.5, fontweight="bold")

plt.tight_layout()
plt.savefig("fig3_escenarios_opex_agua.png", dpi=300)
plt.close()

print("Listo: fig1_tradeoff_green_ai.png, fig2_error_y_tiempo.png y fig3_escenarios_opex_agua.png generadas.")