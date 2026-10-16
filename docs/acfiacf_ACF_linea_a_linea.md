# Implementación Python de la ACF (`acfiacf`) — explicación línea por línea

Se explican los tres archivos que calculan la ACF: `src/acfiacf/filters.py`, `src/acfiacf/correlogram.py` y `src/acfiacf/acf_factors.py`. Los números `L17`, `L36`… son números de línea de cada archivo.
Para el `ACF.py` de Sato, ver `ACF_Sato_linea_a_linea.md` (mismo estilo).

## Diferencia de enfoque con el script de Sato

| Script de Sato | Esta implementación |
|---|---|
| Un único archivo, todo en variables sueltas | Funciones chicas, cada una hace una cosa y se puede probar sola |
| Procesa todos los cuadros **a la vez** en matrices enormes | Procesa **un cuadro por vez** (poco consumo de memoria) |
| Normalizador con suma móvil (recursivo) | Normalizador exacto con **suma acumulada** |
| 8 bloques de código casi idénticos para τe | Una sola función `regression_points` usada 12 veces |
| τe en ms en un camino y en s en otro | Siempre en **segundos** dentro de las funciones; el pipeline convierte a ms una sola vez |

Flujo general (lo que hace `running_acf_parameters`):

```
señal ─► a_weighting (filters.py) ─► running_nacf (correlogram.py) ─► por cada cuadro: phi0_db, tau1_phi1, wphi0, tau_e (acf_factors.py)
```

---

# 1. `filters.py` — filtro de ponderación A (33 líneas)

- **L1–L7** Documentación. Resume que es la misma definición analógica que usa Sato (`adsgn.m`): 4 ceros en el origen y 6 polos; se pasa a digital con la transformada bilineal y se implementa en **secciones de segundo orden (SOS)**, que es numéricamente más estable que un solo polinomio.
- **L8** `import numpy as np` — arrays numéricos.
- **L9** `from scipy.signal import bilinear_zpk, sosfilt, sosfreqz, zpk2sos` — `bilinear_zpk`: transformada bilineal partiendo de ceros, polos y ganancia; `zpk2sos`: convierte esos ceros/polos/ganancia en secciones de segundo orden; `sosfilt`: aplica un filtro en forma SOS a una señal; `sosfreqz`: calcula su respuesta en frecuencia.
- **L11** `F1, F2, F3, F4 = 20.598997, 107.65265, 737.86223, 12194.217` — las cuatro frecuencias características de la curva A (Hz), asignadas de una vez a cuatro nombres. Están en mayúscula por ser constantes.
- **L12** `A1000 = 1.9997` — corrección (dB) que hace que la ganancia sea 0 dB a 1 kHz.
- **L15** `def a_weighting_sos(fs):` — define la función que construye el filtro para una frecuencia de muestreo `fs`.
- **L16** Documentación de la función.
- **L17** `z = np.zeros(4)` — los **ceros** del filtro analógico: cuatro ceros en `s = 0` (esto es el `s⁴` del numerador).
- **L18** `p = -2 * np.pi * np.array([F1, F1, F4, F4, F2, F3])` — los **polos**: `s = −2πf` para cada frecuencia (F1 y F4 aparecen dos veces: polos dobles). El signo menos los pone en el semiplano estable.
- **L19** `k = (2 * np.pi * F4) ** 2 * 10 ** (A1000 / 20)` — la **ganancia**: `(2π·F4)²` por el factor `10^(A1000/20)` (pasa dB a veces).
- **L20** `zd, pd, kd = bilinear_zpk(z, p, k, fs)` — pasa el filtro analógico a digital (ceros `zd`, polos `pd`, ganancia `kd` en el plano z), para esa `fs`.
- **L21** `return zpk2sos(zd, pd, kd)` — devuelve el filtro como matriz SOS (cada fila es una sección de 2.º orden con 6 coeficientes).
- **L24** `def a_weighting(x, fs):` — función que filtra una señal.
- **L25** Documentación.
- **L26** `return sosfilt(a_weighting_sos(fs), x, axis=0)` — construye el filtro y lo aplica a `x` a lo largo del eje 0 (el tiempo). Si `x` es estéreo, filtra cada columna por separado.
- **L29** `def a_weighting_response_db(freqs, fs):` — función auxiliar para graficar y verificar el filtro.
- **L30** Documentación.
- **L31** `_, h = sosfreqz(a_weighting_sos(fs), worN=np.asarray(freqs, float), fs=fs)` — evalúa la respuesta del filtro en las frecuencias pedidas (en Hz). Devuelve (frecuencias, respuesta compleja `h`); el `_` descarta las frecuencias porque ya se conocen.
- **L32** `return 20 * np.log10(np.abs(h))` — módulo de la respuesta en decibeles.

---

# 2. `correlogram.py` — ACF normalizada y correlograma (87 líneas)

- **L1–L10** Documentación con la definición (Sato & Wu 2011, ecs. 1 y 2): `Φ(τ)` es el promedio del producto de la señal por ella misma corrida, y `φ(τ) = Φ(τ)/√(Φ(0;t)·Φ(0;t+τ))`. Aclara que acá se usan **sumas** y se omite el `1/2T`, que se simplifica al dividir.
- **L11** `from dataclasses import dataclass` — permite definir clases-contenedor con poco código.
- **L13** `import numpy as np`.
- **L14** `from scipy.fft import irfft, next_fast_len, rfft` — `rfft`/`irfft`: transformada de Fourier directa e inversa para señales **reales** (más rápida que la compleja); `next_fast_len`: el menor largo ≥ al pedido para el cual la FFT es rápida.

## `frame_nacf` — ACF normalizada de **un** cuadro (L17–L41)

- **L17** `def frame_nacf(frame, fs, int_s, tmax):` — recibe un cuadro de muestras, `fs`, la ventana de integración `int_s` (s) y el retardo máximo `tmax` (s).
- **L18–L23** Documentación: el cuadro necesita al menos `N + K` muestras; devuelve `phi` (K valores) y `r0` (energía de la ventana).
- **L24** `n = int(round(int_s * fs))` — `N`: muestras de la ventana de integración (se redondea, no se trunca, para evitar errores de coma flotante como 44099,999…).
- **L25** `k = int(round(tmax * fs))` — `K`: cantidad de retardos (0 … K−1).
- **L26** `x = np.asarray(frame[: n + k], dtype=float)` — toma exactamente las primeras `N+K` muestras y las convierte a decimales de 64 bits.
- **L27–L28** `if x.size < n + k: raise ValueError(...)` — si el cuadro es más corto de lo necesario, avisa con un error claro en vez de seguir con datos incompletos.
- **L29** `x = x - x.mean()` — resta la media del cuadro (quita la continua).
- **L31** `nfft = next_fast_len(n + k)` — largo de FFT: al menos `N+K` (suficiente para que la correlación circular **no dé la vuelta** sobre los retardos de interés) y de tamaño "cómodo" para la FFT.
- **L32** `a = rfft(x[:n], nfft)` — espectro de la copia **truncada** a la ventana de integración (solo las primeras N muestras), rellenada con ceros hasta `nfft`.
- **L33** `b = rfft(x, nfft)` — espectro de la copia **completa** (ventana más retardo máximo).
- **L34** `r = irfft(np.conj(a) * b, nfft)[:k]` — multiplicar un espectro por el conjugado del otro y volver al tiempo da la correlación: `r[j] = Σ x[n]·x[n+j]` con `n` de 0 a N−1. Se queda con los primeros `K` retardos. (Es siempre una suma de **exactamente N** productos.)
- **L36** `c = np.concatenate(([0.0], np.cumsum(x**2)))` — suma acumulada de los cuadrados, con un 0 adelante: `c[m] = Σ_{n<m} x[n]²`.
- **L37** `e = c[n : n + k] - c[:k]` — `e[j] = c[N+j] − c[j]` = energía de la ventana de N muestras **corrida j muestras**: es el `Φ(0; t+τ)` del denominador. Salen todos los retardos de una vez, sin bucles.
- **L38** `r0 = r[0]` — correlación en retardo 0: la energía de la ventana (el `Φ(0; t)`).
- **L39–L40** `if not np.isfinite(r0) or r0 <= 1e-30: return np.full(k, np.nan), 0.0` — si el cuadro es **silencio digital** (energía nula) o inválido, φ no está definida: devuelve NaN en vez de dividir por cero.
- **L41** `return r / np.sqrt(r0 * e), r0` — la ACF normalizada `φ[j] = r[j] / √(r0·e[j])` y la energía `r0`.

## `direct_nacf` — lo mismo, a fuerza bruta (L44–L52)

Sirve **solo para verificar** `frame_nacf` (es lenta).

- **L44–L49** Igual que antes: `N`, `K`, recorte del cuadro, resta de la media.
- **L50** `r = np.array([np.dot(x[:n], x[j : j + n]) for j in range(k)])` — para cada retardo `j`, producto escalar (suma de productos) entre la ventana y la ventana corrida `j` muestras: la definición directa de `r[j]`.
- **L51** `e = np.array([np.dot(x[j : j + n], x[j : j + n]) for j in range(k)])` — energía de cada ventana corrida (producto de la ventana corrida consigo misma).
- **L52** `return r / np.sqrt(r[0] * e), r[0]` — normaliza igual que `frame_nacf`.

## `RunningACF` — contenedor del resultado (L55–L63)

- **L55** `@dataclass` — decorador: genera automáticamente el constructor de la clase.
- **L56** `class RunningACF:` — una clase que solo guarda datos.
- **L57** Documentación.
- **L59** `t: np.ndarray` — tiempo de inicio de cada cuadro (s), forma `(n_frames,)`.
- **L60** `tau: np.ndarray` — eje de retardos (s), forma `(K,)`.
- **L61** `phi: np.ndarray` — la ACF normalizada, una fila por cuadro, forma `(n_frames, K)`.
- **L62** `r0: np.ndarray` — energía de la ventana de cada cuadro.
- **L63** `fs: float` — frecuencia de muestreo.

## `running_nacf` — correlograma corrido (L66–L86)

- **L66** `def running_nacf(x, fs, int_s=1.0, tmax=0.2, step=0.1):` — valores por defecto = los de Sato.
- **L67–L70** Documentación: se usan solo cuadros **completos**.
- **L71** `x = np.asarray(x, dtype=float)` — asegura un array de decimales.
- **L72** `n = int(round(int_s * fs))` — muestras de integración.
- **L73** `k = int(round(tmax * fs))` — retardos.
- **L74** `hop = int(round(step * fs))` — avance entre cuadros, en muestras.
- **L75** `length = n + k` — largo de cada cuadro.
- **L76** `n_frames = 1 + (len(x) - length) // hop if len(x) >= length else 0` — cantidad de cuadros completos: el primero más uno por cada paso que cabe en lo que sobra (`//` es división entera). Si la señal es más corta que un cuadro, 0.
- **L77–L78** `if n_frames < 1: raise ValueError(...)` — error claro si la señal es demasiado corta.
- **L79** `phi = np.empty((n_frames, k))` — reserva la matriz de resultados (sin inicializar).
- **L80** `r0 = np.empty(n_frames)` — reserva el vector de energías.
- **L81** `for i in range(n_frames):` — un cuadro por vez.
- **L82** `start = i * hop` — muestra donde arranca el cuadro `i`.
- **L83** `phi[i], r0[i] = frame_nacf(x[start : start + length], fs, int_s, tmax)` — recorta el cuadro, calcula su ACF y guarda la fila `i` de `phi` y la energía.
- **L84** `t = np.arange(n_frames) * hop / fs` — instantes de inicio en segundos.
- **L85** `tau = np.arange(k) / fs` — retardos en segundos (0, 1/fs, …).
- **L86** `return RunningACF(t=t, tau=tau, phi=phi, r0=r0, fs=fs)` — devuelve todo junto.

---

# 3. `acf_factors.py` — factores de la ACF (169 líneas)

- **L1–L5** Documentación: todos los tiempos salen **en segundos**; sigue a `ACF.py` de Sato (abril 2024).
- **L6** `from typing import NamedTuple` — para crear una tupla con nombres (`TauE`).
- **L8** `import numpy as np`.
- **L10** `from .correlogram import running_nacf` — importa desde el archivo vecino (el punto significa "del mismo paquete").
- **L11** `from .filters import a_weighting` — idem, el filtro A.

## `phi0_db` — Φ(0) en dB (L14–L16)

- **L14** `def phi0_db(r0):` — recibe la energía de la ventana.
- **L15** Documentación.
- **L16** `return 10 * np.log10(r0) if r0 > 0 else np.nan` — pasa a decibeles; si la energía es 0 no existe el logaritmo y devuelve NaN.

## `tau1_phi1` — altura tonal (L19–L43)

- **L19** `def tau1_phi1(phi, fs, mintau1=0.0, maxtau1=0.02, weight=0.01, refine=False):` — `phi` es la ACF de un cuadro; `mintau1`/`maxtau1` limitan el rango de búsqueda (s); `weight` es la constante de la ponderación exponencial (10 ms); `refine` activa el afinado parabólico.
- **L20–L26** Documentación.
- **L27** `phi = np.asarray(phi, float)` — convierte a array de decimales.
- **L28** `neg = np.flatnonzero(phi < 0)` — índices de todas las muestras negativas de φ.
- **L29–L30** `if neg.size == 0: return np.nan, np.nan` — si φ nunca es negativa no hay cruce por cero y τ1 no se puede definir: devuelve NaN (el script de Sato falla o arrastra el valor anterior).
- **L31** `tg = max(int(neg[0]), int(mintau1 * fs))` — empieza a buscar en el primer cruce por cero (`neg[0]`), salvo que el mínimo pedido sea mayor.
- **L32** `hi = min(int(maxtau1 * fs), phi.size - 1)` — fin de la búsqueda: `maxtau1` en muestras, sin pasarse del largo de φ.
- **L33–L34** `if hi <= tg: return np.nan, np.nan` — si el rango quedó vacío, no hay resultado.
- **L35** `tau = np.arange(phi.size) / fs` — eje de retardos en segundos.
- **L36** `seg = phi[tg:hi] * np.exp(-tau[tg:hi] / weight)` — φ en el rango de búsqueda multiplicada por `e^(−τ/10 ms)`: favorece los picos cercanos. (Sato usa `k+1` en lugar de `k`; diferencia despreciable.)
- **L37** `idx = tg + int(np.argmax(seg))` — posición del máximo de la curva ponderada, llevada de vuelta al índice de φ sumando `tg`.
- **L38** `if refine and 0 < idx < phi.size - 1:` — afinado opcional, solo si el pico no está en un borde (se necesitan vecinos a ambos lados).
- **L39** `y0, y1, y2 = phi[idx - 1], phi[idx], phi[idx + 1]` — φ en el pico y en sus dos vecinos.
- **L40** `den = y0 - 2 * y1 + y2` — denominador de la parábola (relacionado con su curvatura).
- **L41** `d = 0.5 * (y0 - y2) / den if den != 0 else 0.0` — corrimiento del vértice de la parábola respecto de `idx`, en muestras (entre −0,5 y 0,5); si `den` es 0 (tres puntos alineados) no corrige.
- **L42** `return (idx + d) / fs, y1 - 0.25 * (y0 - y2) * d` — τ1 afinado (en s) y la altura de la parábola en su vértice.
- **L43** `return idx / fs, phi[idx]` — sin afinar: retardo de la muestra y valor de φ en ella.

## `wphi0` — ancho alrededor del origen (L46–L58)

- **L46** `def wphi0(phi, fs, level=0.5):` — `level` es el nivel de φ al que se mide el ancho.
- **L47–L51** Documentación.
- **L52** `phi = np.asarray(phi, float)`.
- **L53** `below = np.flatnonzero(phi[1:] < level)` — índices (contados desde la segunda muestra) donde φ ya está por debajo del nivel. Se salta `phi[0]` (que vale 1).
- **L54–L55** `if below.size == 0: return np.nan` — si φ nunca baja de ese nivel, no hay ancho.
- **L56** `i = int(below[0]) + 1` — índice real (en φ) de la primera muestra por debajo del nivel; el `+1` compensa el `phi[1:]`.
- **L57** `frac = (phi[i - 1] - level) / (phi[i - 1] - phi[i])` — **interpolación lineal**: qué fracción de muestra hay que avanzar desde `i−1` para llegar a `level` (0 = en `i−1`, 1 = en `i`).
- **L58** `return 2 * (i - 1 + frac) / fs` — retardo del cruce (en muestras → segundos) **por 2**: el ancho total a ambos lados de τ = 0.

## `TauE` — resultado de τe (L61–L64)

- **L61** `class TauE(NamedTuple):` — una tupla con campos con nombre: se puede leer `res.taue`, `res.r`, `res.delta`.
- **L62** `taue: float  # [s]` — duración efectiva en segundos.
- **L63** `r: float` — coeficiente de correlación de la regresión (criterio R > 0,85).
- **L64** `delta: float` — el Δ con el que se hizo la regresión (s); 0 si no hubo regresión.

## `regression_points` — picos de la envolvente (L67–L82)

- **L67** `def regression_points(lg, fs, delta, n_win):` — `lg` es φ en dB (`10·log10|φ|`), `delta` el ancho de ventana (s), `n_win` cuántas ventanas.
- **L68–L72** Documentación: ventanas `[iΔ, (i+1)Δ)` para `i = 1 … n_win` (la primera, `[0, Δ)`, se omite como en Sato).
- **L73** `taus, vals = [], []` — dos listas vacías donde se acumulan los puntos.
- **L74** `for i in range(1, n_win + 1):` — recorre las ventanas.
- **L75** `lo = int(round(i * delta * fs))` — muestra donde empieza la ventana (se redondea; Sato trunca).
- **L76** `hi = int(round((i + 1) * delta * fs))` — donde termina (exclusiva).
- **L77–L78** `if hi > lg.size or hi <= lo: break` — si la ventana se sale de los datos disponibles, o quedó vacía, se detiene (Sato daría error).
- **L79** `j = lo + int(np.argmax(lg[lo:hi]))` — posición del **máximo en dB** dentro de la ventana, expresada en índice de `lg`.
- **L80** `taus.append(j / fs)` — retardo del pico (s).
- **L81** `vals.append(lg[j])` — valor del pico (dB).
- **L82** `return np.array(taus), np.array(vals)` — devuelve ambas listas como arrays.

## `_regression` — recta y extrapolación a −10 dB (L85–L93)

El guion bajo inicial indica que es una función de uso interno.

- **L85** `def _regression(lg, fs, delta, n_win):`.
- **L86** Documentación.
- **L87** `taus, vals = regression_points(lg, fs, delta, n_win)` — obtiene los puntos de la envolvente.
- **L88–L89** `if len(taus) < 3: return np.nan, np.nan` — con menos de 3 puntos la regresión no es confiable: devuelve NaN.
- **L90** `slope, intercept = np.polyfit(taus, vals, 1)` — recta `dB = slope·τ + intercept` por mínimos cuadrados.
- **L91** `r = -np.corrcoef(taus, vals)[0, 1]` — coeficiente de correlación (R) con el signo cambiado, para que un buen ajuste dé un número positivo cercano a 1.
- **L92** `taue = (-10 - intercept) / slope if slope != 0 else np.nan` — retardo en que la recta llega a −10 dB (en **segundos**, porque `taus` está en segundos); si la pendiente es 0 (recta horizontal) no hay cruce y da NaN.
- **L93** `return taue, r`.

## `_first_below` — último recurso (L96–L98)

- **L96** `def _first_below(phi, fs, level=0.1):`.
- **L97** `idx = np.flatnonzero(phi < level)` — índices donde φ es menor que 0,1.
- **L98** `return idx[0] / fs if idx.size else np.nan` — el primero de ellos en segundos; NaN si no existe.

## `tau_e` — método iterativo (L101–L129)

- **L101** `def tau_e(phi, fs, phi1):` — necesita φ1 para decidir si hay correlación suficiente.
- **L102–L109** Documentación con los 3 pasos del método.
- **L110** `phi = np.asarray(phi, float)`.
- **L111** `if not np.isfinite(phi1) or phi1 <= 0.1:` — si φ1 no existe (NaN) o es ≤ 0,1…
- **L112** `return TauE(_first_below(phi, fs), 0.0, 0.0)` — …no hay regresión: τe = primer retardo con φ<0,1, `R = 0`, `Δ = 0`. **Sale en segundos**, igual que en los demás caminos.
- **L113** `lg = 10 * np.log10(np.maximum(np.abs(phi), 1e-12))` — φ en dB; `np.maximum(…, 1e-12)` evita el logaritmo de 0 (−∞).
- **L115** `best = TauE(np.nan, -np.inf, 0.0)` — mejor resultado hasta ahora: se parte de uno "infinitamente malo" (R = −∞) para que cualquier regresión lo supere.
- **L116** `for ms in range(3, 11):` — Δ = 3, 4, …, 10 ms.
- **L117** `te, r = _regression(lg, fs, ms / 1000, 9)` — regresión con ese Δ y 9 ventanas (`ms/1000` pasa ms a s).
- **L118** `if np.isfinite(r) and r > best.r:` — si el R es válido y mejora al mejor anterior…
- **L119** `best = TauE(te, r, ms / 1000)` — …se lo guarda como nuevo mejor.
- **L120** `for ms, n_win in ((20, 9), (30, 5), (40, 4), (50, 3)):` — Δ largos con su cantidad de ventanas (como en Sato).
- **L121–L122** `if best.r >= 0.85: break` — si el mejor R ya llega al criterio, no hace falta seguir.
- **L123** `te, r = _regression(lg, fs, ms / 1000, n_win)` — prueba ese Δ.
- **L124–L125** Igual que L118–L119: se queda con él solo si R es mayor.
- **L127** `if not np.isfinite(best.taue) or best.taue < 0:` — si no hubo ninguna regresión válida o τe dio negativo…
- **L128** `return TauE(_first_below(phi, fs), 0.0, 0.0)` — …se usa el respaldo (primer retardo con φ<0,1).
- **L129** `return best` — τe, R y Δ del mejor ajuste.

## `running_acf_parameters` — pipeline completo (L132–L168)

- **L132–L143** Firma de la función con sus parámetros: señal `x`, `fs`, ventana `int_s`, retardo máximo `tmax`, paso `step`, `a_weight` (aplicar filtro A), límites de τ1, nivel para Wφ(0) y `refine`.
- **L144–L148** Documentación: devuelve un diccionario de arrays, uno por cuadro, con las mismas unidades que la planilla de Sato.
- **L149** `x = np.asarray(x, float)` — asegura array de decimales.
- **L150–L151** `if x.ndim == 2: x = x[:, 0]` — si es estéreo, se queda con el primer canal (igual que Sato).
- **L152** `y = a_weighting(x, fs) if a_weight else x` — aplica el filtro A, o deja la señal sin filtrar.
- **L153** `cg = running_nacf(y, fs, int_s=int_s, tmax=tmax, step=step)` — calcula el correlograma de todos los cuadros.
- **L154** `n = cg.phi.shape[0]` — cantidad de cuadros.
- **L155** `out = {k: np.full(n, np.nan) for k in (...)}` — crea un diccionario con un vector de `n` NaN por cada factor; los NaN marcan "no calculado" (si algo falla en un cuadro, queda NaN y no un número engañoso).
- **L156** `for i in range(n):` — recorre los cuadros.
- **L157** `phi = cg.phi[i]` — ACF del cuadro `i`.
- **L158** `out["phi0_db"][i] = phi0_db(cg.r0[i])` — Φ(0) en dB.
- **L159** `t1, p1 = tau1_phi1(phi, fs, mintau1, maxtau1, refine=refine)` — τ1 (s) y φ1.
- **L160** `out["tau1_ms"][i] = t1 * 1000` — τ1 a milisegundos.
- **L161** `out["phi1"][i] = p1` — φ1.
- **L162** `out["wphi0_ms"][i] = wphi0(phi, fs, wphi_level) * 1000` — Wφ(0) a milisegundos.
- **L163** `te = tau_e(phi, fs, p1)` — τe (con R y Δ).
- **L164** `out["taue_ms"][i] = te.taue * 1000` — τe a milisegundos (**siempre** la misma conversión, también en los casos de respaldo).
- **L165** `out["taue_R"][i] = te.r` — R de la regresión.
- **L166** `out["delta_ms"][i] = te.delta * 1000` — Δ usado, en ms.
- **L167** `out["time_s"] = cg.t` — agrega el eje de tiempo (instante de inicio de cada cuadro).
- **L168** `return out`.

---

## Resumen: dónde está cada cosa de Sato

| En Sato (`ACF.py`) | Acá |
|---|---|
| L49–L63 filtro A (`bilinear` + `lfilter`) | `filters.py` (`a_weighting`, forma SOS) |
| L66–L76 armado de cuadros y resta de media | `correlogram.running_nacf` + L29 de `frame_nacf` |
| L78–L84 correlación por FFT | `frame_nacf` L31–L34 |
| L86–L105 normalizador y φ | `frame_nacf` L36–L41 (suma acumulada exacta) |
| L114 Φ(0) | `phi0_db` |
| L116–L128 τ1, φ1 | `tau1_phi1` |
| L130–L135 Wφ(0) | `wphi0` |
| L137–L386 τe | `regression_points`, `_regression`, `tau_e` |
| L395–L398 tabla y guardado | el diccionario de `running_acf_parameters` (el guardado en archivo no está implementado) |
