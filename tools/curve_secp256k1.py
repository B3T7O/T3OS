import matplotlib.pyplot as plt
import numpy as np

# La ecuación de Bitcoin es y^2 = x^3 + 7
def plot_curva_real():
    x = np.linspace(-2, 5, 400)
    y2 = x**3 + 7
    # Solo graficamos donde y^2 es positivo
    mask = y2 >= 0
    x = x[mask]
    y2 = y2[mask]
    
    y_pos = np.sqrt(y2)
    y_neg = -np.sqrt(y2)

    plt.figure(figsize=(10, 5))
    plt.plot(x, y_pos, 'b-', label='y = +√(x³ + 7)')
    plt.plot(x, y_neg, 'b-')
    plt.axhline(0, color='black', linewidth=0.5)
    plt.axvline(0, color='black', linewidth=0.5)
    plt.title("Curva Elíptica secp256k1 (Números Reales)")
    plt.grid(True)
    plt.legend()
    plt.savefig("data/processed/curva_real.png")
    plt.show()
    print("✅ Gráfico de la curva real guardado en data/processed/curva_real.png")

# Simulación en un Campo Finito pequeño (ej. p=97 para visualizar)
def plot_curva_finita(p=97):
    x_points = []
    y_points = []
    
    # Encontramos todos los puntos (x, y) que cumplen y^2 = x^3 + 7 mod p
    for x in range(p):
        y2 = (x**3 + 7) % p
        for y in range(p):
            if (y*y) % p == y2:
                x_points.append(x)
                y_points.append(y)
                
    plt.figure(figsize=(8, 8))
    plt.scatter(x_points, y_points, color='red', s=10)
    plt.title(f"Curva secp256k1 sobre Campo Finito (p={p})")
    plt.xlabel("x")
    plt.ylabel("y")
    plt.grid(True, linestyle='--', alpha=0.5)
    plt.savefig("data/processed/curva_finita.png")
    plt.show()
    print(f"✅ Gráfico de la curva finita guardado en data/processed/curva_finita.png")
    print(f"🔐 Total de puntos en esta curva (p={p}): {len(x_points)}")

if __name__ == "__main__":
    print("Generando gráficos de la Curva Elíptica de Bitcoin...")
    plot_curva_real()
    plot_curva_finita(p=97)
