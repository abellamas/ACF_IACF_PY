# `ACF.py` de Sato — explicación línea por línea

Archivo explicado: `Software Sato\ACF_IACF\ACF.py` (versión del 2 de abril de 2024, 400 líneas). Los números `L15`, `L66`… son los números de línea de ese archivo.
Este archivo **no se modificó**: es solo lectura.

## Visión general (qué hace el script entero)

```
 elegir WAV ─► leer ─► pasar a [-1,1] ─► (1er canal) ─► filtro A ─► armar cuadros ─► ACF de todos los cuadros (FFT)
                                                                                     │
            guardar .xls ◄─ tabla (1 fila por cuadro) ◄─ factores por cuadro ◄─ normalizar (ACF → φ(τ))
                                                      Φ(0), τ1, φ1, Wφ(0), τe, R
```

Son dos partes grandes: **L66–L105** calcula el *correlograma* (la matriz φ(τ) para todos los cuadros a la vez) y **L108–L395** recorre los cuadros y extrae los factores de cada uno.

Convenciones que ayudan a leer:
- Las matrices de datos tienen **una columna por cuadro** y **una fila por muestra (o por retardo)**.
- `fs` es la frecuencia de muestreo (Hz). Un retardo de `k` muestras equivale a `k/fs` segundos.
- El código viene de MATLAB (donde los índices empiezan en 1); por eso hay varios `-1` y `+1` que parecen raros.

---

## 1. Encabezado y librerías (L1–L20)

- **L1–L14** Texto entre `"""…"""`: la documentación del archivo. Dice que es un port a Python de los programas MATLAB de Sato (AES 2014), que los parámetros iniciales están en las líneas 38–47, y que `Corr` (la última columna de la salida) mide cuán bien ajusta la recta de la regresión de τe: si es menor que 0,85, τe es dudoso. No ejecuta nada.
- **L15** `import tkinter as tk` — trae la librería de ventanas de Python (se usa solo para abrir el diálogo de elegir archivo).
- **L16** `from tkinter import filedialog` — trae del mismo paquete la función que abre el selector de archivos.
- **L17** `import numpy as np` — numpy, la librería de arrays numéricos; se abrevia `np`.
- **L18** `from numpy import pi, polymul` — importa la constante π y `polymul`, que **multiplica dos polinomios** (recibe listas de coeficientes, del exponente más alto al más bajo).
- **L19** `from scipy.io import wavfile` — para leer archivos WAV.
- **L20** `from scipy.signal import bilinear, lfilter` — `bilinear` convierte un filtro analógico en digital (transformada bilineal); `lfilter` aplica un filtro digital a una señal.

## 2. Elegir y leer el archivo (L22–L36)

- **L22** Comentario de sección.
- **L23** `root = tk.Tk()` — crea la ventana principal de tkinter (hace falta para poder abrir el diálogo).
- **L24** `root.withdraw()` — la oculta, para que solo se vea el diálogo.
- **L25** `file_path = filedialog.askopenfilename(...)` — abre el selector; `title` es el título de la ventana y `filetypes` muestra solo archivos `*.wav`. Devuelve la ruta elegida como texto (vacía si se cancela, y entonces la línea siguiente falla).
- **L26** `fs, y = wavfile.read(file_path)` — lee el WAV: `fs` es la frecuencia de muestreo y `y` el array con las muestras (enteros de 16 bits normalmente). Forma `(n,)` si es mono y `(n, canales)` si tiene varios.
- **L28** `normalized_y = y / 32767` — pasa los enteros (−32768…32767) a decimales entre −1 y 1. Supone WAV de **16 bits**; con otro formato la escala sale mal.
- **L29** `file = file_path` — guarda la ruta para armar después el nombre del archivo de salida.
- **L31** `if len(normalized_y.shape) == 1:` — `shape` tiene 1 elemento si el archivo es mono.
- **L32** `y_mono = normalized_y` — mono: se usa tal cual.
- **L33** `else:` — varios canales.
- **L34** `y_mono = normalized_y[:, 0]` — se queda con la **primera columna** (primer canal). `:` = todas las filas, `0` = columna 0.
- **L36** `tv = np.arange(len(y_mono)) / fs` — vector de tiempos de cada muestra (0, 1/fs, 2/fs…). **Nunca se vuelve a usar** en el script.

## 3. Parámetros (L38–L47)

- **L39** `int_val = 1.0` — duración de la ventana de integración (2T), 1 s.
- **L40** `runstep = 0.1` — cada cuántos segundos empieza un cuadro nuevo (el "paso"), 0,1 s.
- **L41** `tmax = 0.2` — retardo máximo de la ACF, 0,2 s.
- **L42** `mintau1 = 0` — retardo mínimo donde se busca el pico de τ1.
- **L43** `maxtau1 = 0.02` — retardo máximo donde se busca τ1 (20 ms).
- **L44** `defwphi0 = 0.5` — nivel de φ con el que se mide el ancho Wφ(0) (la mitad).
- **L47** `aflt = 1` — 1 = aplicar filtro A; cualquier otro valor lo omite.

## 4. Filtro de ponderación A (L49–L63)

- **L49** `if aflt == 1:` — solo si el filtro está activado.
- **L50–L53** `f1…f4` — las cuatro frecuencias de corte de la curva A (Hz): 20,6; 107,7; 737,9; 12194.
- **L54** `A1000 = 1.9997` — corrección en dB para que la ganancia valga 0 dB a 1 kHz.
- **L55** `NUMs = [...]` — numerador de la función de transferencia analógica: `K·s⁴`, escrito como lista de coeficientes `[K, 0, 0, 0, 0]`, con `K = (2π f4)²·10^(A1000/20)`. (`10**(A1000/20)` pasa dB a veces.)
- **L56–L57** `DENs = polymul([1, 4π f4, (2π f4)²], [1, 4π f1, (2π f1)²])` — cada corchete es el polinomio `s² + 2·(2πf)·s + (2πf)²`, que es `(s + 2πf)²`: un **polo doble**. Se multiplican los dos: polos dobles en f4 y en f1.
- **L58–L59** `DENs = polymul(polymul(DENs, [1, 2π f3]), [1, 2π f2])` — se multiplica por `(s + 2π f3)` y por `(s + 2π f2)`: dos polos simples. Quedan 6 polos en total.
- **L60** `B, A = bilinear(NUMs, DENs, fs)` — pasa el filtro analógico a digital con la transformada bilineal para la `fs` del archivo. `B` y `A` son los coeficientes del filtro digital.
- **L61** `yfilt = lfilter(B, A, y_mono)` — aplica el filtro a la señal. Resultado: `yfilt`, la señal ponderada.
- **L62–L63** `else: yfilt = y_mono` — sin filtro, la señal queda igual.

## 5. Correlograma: cuadros y ACF (L65–L105)

### 5.1 Dónde empieza cada cuadro (L66–L71)

- **L66** `dl = int((int_val + tmax) * fs)` — largo de cada cuadro **en muestras**: ventana de integración más retardo máximo (1,2 s ⇒ 52 920 muestras a 44,1 kHz).
- **L67** `noverlap = dl - int(runstep * fs)` — cuántas muestras se **superponen** dos cuadros consecutivos (el largo menos el avance del paso).
- **L68** `ncol = int((len(yfilt) - noverlap) / (dl - noverlap))` — cantidad de cuadros que entran completos. `dl - noverlap` es el avance entre cuadros (el paso en muestras).
- **L69** `colindex = np.arange(ncol) * (dl - noverlap)` — muestra en la que arranca cada cuadro: 0, paso, 2·paso, … (indexado desde 0).
- **L70** `rowindex = np.arange(1, dl + 1)` — números 1, 2, …, dl (estilo MATLAB, desde 1).
- **L71** `taxis = (colindex) / fs` — instante de inicio de cada cuadro, en segundos.

### 5.2 Armar la matriz de cuadros (L73–L76)

- **L73** `dat = np.zeros((dl, ncol))` — matriz vacía de `dl` filas × `ncol` columnas (una columna por cuadro).
- **L74** `dat[:, :] = yfilt[rowindex[:, np.newaxis] + colindex[np.newaxis, :] - 1]` — arma una tabla de índices del mismo tamaño (`fila + inicio_de_cada_cuadro - 1`; el `-1` compensa que `rowindex` empieza en 1) y con ella **recorta todos los cuadros de una vez**: la columna `j` queda con las muestras `colindex[j]` … `colindex[j]+dl-1`. Esa tabla de índices es del tamaño de toda la matriz, y por eso con señales largas gasta mucha memoria.
- **L75–L76** `for i in range(ncol): dat[:, i] = dat[:, i] - np.mean(dat[:, i])` — a cada cuadro (columna) le **resta su media**, para eliminar la componente continua.

### 5.3 Correlación con FFT (L78–L84)

La idea: la correlación entre el cuadro completo y una copia *truncada* a la ventana de integración se calcula multiplicando espectros.

- **L78** `dat2 = dat.copy()` — copia independiente de la matriz.
- **L79** `dat2[int(fs*int_val)-1:, :] = 0` — en la copia, pone en cero desde la muestra `fs·int_val − 1` hasta el final. Queda solo la parte de la ventana de integración (N−1 muestras no nulas: un desfasaje de una muestra, sin importancia práctica).
- **L80** `fft_dat = np.fft.fft(dat, axis = 0)` — transformada de Fourier de cada columna (`axis=0` = a lo largo del tiempo).
- **L81** `fft_dat2_conj = np.conj(np.fft.fft(dat2, axis = 0))` — lo mismo para la copia truncada y luego el **conjugado complejo**.
- **L82** `cor2_freq_domain = fft_dat * fft_dat2_conj` — producto elemento a elemento. En frecuencia, multiplicar por el conjugado equivale a correlacionar en el tiempo.
- **L83** `cor2 = np.real(np.fft.ifft(cor2_freq_domain, axis = 0))` — vuelve al tiempo; `real` descarta la parte imaginaria (que es solo error numérico). Ahora `cor2[k, j]` es la suma de productos `x[n]·x[n+k]` del cuadro `j` (todavía **sin normalizar**).
- **L84** `cor2 = cor2[:int(tmax*fs), :]` — se queda con los retardos 0 … `tmax` (el resto no interesa).

### 5.4 Normalizador (L86–L101)

La ACF normalizada es `r[k] / √(Φ(0)·E[k])`, donde `E[k]` es la energía de la ventana **desplazada** `k` muestras. Acá se calcula `√(Φ(0)·E[k])` para todos los retardos.

- **L86** `normalizer = np.zeros((int(tmax*fs), ncol))` — matriz vacía: una fila por retardo, una columna por cuadro.
- **L87** `n = 0` — contador de la fila que se va a llenar.
- **L88** `lag = 0` — retardo inicial.
- **L89** `tmp1 = dat[:int(fs*int_val), :]` — primeras N muestras de cada cuadro (la ventana de integración).
- **L90** `tmp2 = dat[lag:int(fs*int_val)+lag, :]` — la misma ventana corrida `lag` muestras (con `lag=0` es idéntica).
- **L91** `tmp = tmp1 * tmp2` — producto muestra a muestra.
- **L92** `Phi_tmp = np.sum(tmp, axis=0)` — suma por columna: con `lag=0` es la energía de la ventana (suma de cuadrados), un número por cuadro.
- **L93** `Phi_t = np.sum(tmp, axis=0)` — se guarda lo mismo en otra variable: la energía de la ventana **sin correr**, que se queda fija.
- **L94** `normalizer[n, :] = np.sqrt(Phi_t * Phi_tmp)` — fila 0 del normalizador: `√(energía·energía)` = la energía. Por eso `normalizer[0, z]` es Φ(0) (se usa en L114).
- **L95** `n += 1` — pasa a la fila siguiente.
- **L97** `for lag in range(1, int(tmax*fs)-1):` — para cada retardo 1 … K−2 (**no llega a K−1**: la última fila queda en cero; ver observaciones).
- **L98** `Phi_tmp -= dat[lag, :]**2` — para actualizar la energía de la ventana corrida sin recalcular todo, **resta el cuadrado de una muestra** que sale de la ventana.
- **L99** `Phi_tmp += dat[int(fs*int_val)+lag, :]**2` — y **suma el cuadrado de una muestra** que entra. (Es una suma móvil. Con las muestras exactas que entran y salen habría una pequeña diferencia de unos pocos términos `x²`, del orden de 1/N de la energía: despreciable.)
- **L100** `normalizer[n, :] = np.sqrt(Phi_t * Phi_tmp)` — fila `n` = `√(Φ(0)·E[lag])`.
- **L101** `n += 1` — siguiente fila.

### 5.5 Normalizar (L103–L105)

- **L103** `cor2 /= normalizer` — divide cada valor por su normalizador: es `φ(τ)`, entre −1 y 1. En la última fila el normalizador vale 0 y aparece el aviso `RuntimeWarning: divide by zero` (afecta solo al retardo de 0,2 s, lejos de donde se miden los factores).
- **L104** `cor = cor2` — otro nombre para la misma matriz (no es una copia).
- **L105** `tauaxis = np.arange(cor.shape[0]) / fs` — eje de retardos en segundos (0, 1/fs, 2/fs, …).

## 6. Factores por cuadro (L107–L395)

- **L108** `RunningFactor = np.zeros((len(taxis), 7))` — tabla de resultados: una fila por cuadro y 7 columnas (tiempo, Φ(0), τ1, φ1, Wφ(0), τe, Corr).
- **L110** `for z in range(len(taxis)):` — recorre los cuadros (`z` = número de cuadro, desde 0).
- **L111** `acfplot = np.column_stack((tauaxis, cor[:, z]))` — matriz de 2 columnas: retardo y φ del cuadro `z`.

### 6.1 Φ(0)

- **L113** Comentario.
- **L114** `Phi0 = 10 * np.log10(normalizer[0, z])` — la energía de la ventana del cuadro `z` en decibeles.

### 6.2 τ1 y φ1 (L116–L128)

- **L117** `for j in range(int(tmax*fs)):` — recorre los retardos.
- **L118** `if acfplot[j, 1] < 0:` — busca el **primer valor negativo** de φ (el primer cruce por cero).
- **L119** `tg = j` — guarda ese índice.
- **L120** `break` — corta el bucle. *(Si φ nunca es negativa, `tg` no se define y queda con el valor del cuadro anterior, o da error en el primer cuadro.)*
- **L121** `if int(mintau1*fs) >= tg:` — si el mínimo pedido por el usuario es mayor que el cruce…
- **L122** `tg = int(mintau1*fs)` — …se empieza a buscar desde el mínimo.
- **L123** `acfplot2 = np.zeros(len(acfplot))` — vector vacío para la curva ponderada.
- **L124–L125** `for k in range(len(acfplot)): acfplot2[k] = acfplot[k, 1] * np.exp(-(k+1) / (0.01 * fs))` — multiplica φ en cada retardo por `e^(−τ/10 ms)` (`k+1` es el retardo en muestras estilo MATLAB; `0.01·fs` son 10 ms en muestras). Así los picos de retardo corto pesan más que los largos.
- **L126** `i_tau = np.argmax(acfplot2[tg:int(maxtau1*fs)])` — índice del **máximo** de la curva ponderada entre el cruce por cero y `maxtau1`. El resultado es relativo al comienzo del recorte.
- **L127** `tau1 = acfplot[i_tau+tg, 0]` — se suma `tg` para volver al índice real y se lee el retardo: es τ1 (en segundos).
- **L128** `phi1 = acfplot[i_tau+tg, 1]` — el valor de φ en ese retardo (ojo: de la curva **sin** ponderar).

### 6.3 Wφ(0) (L130–L135)

- **L131–L134** Busca el primer retardo `l` donde φ cae por debajo de `defwphi0` (0,5) y lo guarda en `tg2`.
- **L135** `width = np.interp(defwphi0, [acfplot[tg2,1], acfplot[tg2-1,1]], [acfplot[tg2,0], acfplot[tg2-1,0]])` — **interpola linealmente** el retardo exacto en que φ vale 0,5, usando las dos muestras que lo rodean (`tg2−1` y `tg2`). `np.interp(x, xp, fp)` pide `xp` creciente: acá `[φ(tg2), φ(tg2−1)]` lo es, porque φ está bajando. `width` es el semiancho (de 0 a ese punto).

### 6.4 τe (L137–L386)

- **L138** `if phi1 <= 0.1:` — si la señal casi no tiene correlación (sin pico claro), no se hace regresión.
- **L139–L142** Busca el primer retardo con φ<0,1 y lo toma como τe (`taue = acfplot[n, 0]`, **en segundos**).
- **L143–L144** `Delta = 0`, `corr = 0` — **código que nunca se ejecuta**: están dentro del `for` después del `break`. Por eso en estos cuadros `Delta` y `corr` conservan el valor del cuadro anterior (o dan error en el primero).
- **L145** `else:` — hay correlación: se hace la regresión.
- **L146** `lgacfplot = ...` — matriz [retardo, φ en dB]: `10·log10(|φ|)`. Se usa el valor absoluto porque φ puede ser negativa.

**Bloque que se repite con Δ = 3, 4, 5, …, 10 ms** (L148–L282: `#taue_03` L148–163, `#taue_04` L165–180, `#taue_05` L182–197, `#taue_06` L199–214, `#taue_07` L216–231, `#taue_08` L233–248, `#taue_09` L250–265, `#taue_10` L267–282). Los 8 bloques son idénticos salvo el valor de Δ (0,003 … 0,010) y el sufijo del nombre. Explicado con el de 3 ms (L148–L163):

- **L148** `#taue_03` — comentario: Δ = 3 ms.
- **L149** `p_taue = np.zeros((10, 2))` — tabla de 10 filas × 2 columnas (retardo, dB) donde se guardan los **picos locales**.
- **L150** `for m in range(1,10):` — `m` = 1, 2, …, 9: nueve ventanas consecutivas (la fila 0 queda en cero a propósito: se omite la ventana [0, Δ)).
- **L151** `start_index = int((m) * 0.003 * fs )` — primera muestra de la ventana `m`: `m·Δ` segundos pasados a muestras.
- **L152** `end_index = int((m+1) * 0.003 * fs )` — última (exclusiva): `(m+1)·Δ`.
- **L153** `r_taue = lgacfplot[start_index:end_index, :]` — recorta esas filas de la tabla [retardo, dB].
- **L154** `ii = np.argmax(r_taue[:, 1])` — posición del **máximo en dB** dentro de la ventana (el pico de la envolvente).
- **L155** `p_taue[m, 1] = r_taue[ii, 1]` — guarda ese valor en dB.
- **L156** `p_taue[m, 0] = r_taue[ii, 0]` — y el retardo en el que ocurre.
- **L157** `index_taue = np.where(p_taue[:, 0] != 0 )[0]` — índices de las filas que se llenaron (retardo ≠ 0): excluye la fila 0.
- **L158** `rr = p_taue[index_taue,:]` — los 9 puntos (retardo, dB) para la regresión.
- **L159** `reg0 = np.polyfit(rr[:, 0], rr[:, 1], 1)` — ajusta una **recta** `dB = a·τ + b`; `reg0 = [a, b]` (pendiente y ordenada).
- **L160** `taue_03 = 1000 * (-10 - reg0[1]) / reg0[0]` — despeja el retardo en que la recta llega a −10 dB: `τ = (−10 − b)/a`. Se multiplica por 1000: queda **en milisegundos**.
- **L161** `cor_03 = -np.corrcoef(rr[:, 0], rr[:, 1])[0, 1]` — coeficiente de correlación entre retardo y dB (`R`); como la pendiente es negativa, el signo menos lo vuelve positivo. Cuanto más cerca de 1, mejor ajusta la recta.
- **L162–L163** `if cor_03.size == 1: cor_03 = np.array([[cor_03, 0.0]])` — resto de la versión MATLAB (allí `corrcoef` devolvía una matriz 2×2). Acá `cor_03` ya es un número, o sea `size == 1` **siempre** es cierto, y se lo envuelve en una matriz `[[R, 0]]` para poder leerlo después como `cor_03[0, 0]`.

**Elegir el mejor Δ entre 3 y 10 ms (L284–L290)**

- **L284–L285** `set_taue = np.array([[taue_03, …, taue_10], [cor_03[0,0], …, cor_10[0,0]]]).T` — arma una tabla con dos filas (los 8 τe y los 8 R) y la **transpone** (`.T`): queda de 8 filas, una por Δ, con columnas (τe, R).
- **L287** `index_taue = np.argmax(set_taue[:, 1])` — qué fila tiene el **R más alto**.
- **L288** `corr = set_taue[index_taue, 1]` — ese R.
- **L289** `taue = set_taue[index_taue, 0]` — el τe de esa fila.
- **L290** `Delta = (index_taue + 3) / 1000` — el Δ que ganó, en segundos (la fila 0 es 3 ms).

**Si ningún R llega a 0,85, se prueban Δ mayores (L292–L378)** — cuatro bloques parecidos al anterior, cada uno solo si `corr < 0.85`:

- **L292–L312** `#taue_20` (Δ = 20 ms). **L293** `if corr < 0.85:` — solo si el mejor R no alcanzó. **L294–L308** igual que el bloque de 3 ms pero con Δ=0,020, y los índices llevan `-1` (`int(m·0.020·fs − 1)`). **L309** `if cor_20[0,0] > corr:` — solo se acepta si este R es mejor que el anterior. **L310–L312** actualiza `Delta = 0.02`, `corr` y `taue`.
- **L314–L334** `#taue_30` (Δ = 30 ms): igual, con una tabla de 6 filas y `m` de 1 a 5 (hasta 180 ms).
- **L336–L356** `#taue_40` (Δ = 40 ms): tabla de 5 filas, `m` de 1 a 4.
- **L358–L378** `#taue_50` (Δ = 50 ms): tabla de 4 filas, `m` de 1 a 3.

**Último recurso (L380–L386)**

- **L380** `if taue < 0:` — si la recta dio un τe negativo (sin sentido físico)…
- **L381–L384** `for p in range(len(acfplot)): if acfplot[p,1] < 0.1: taue = acfplot[p,0]; break` — …se usa el primer retardo con φ<0,1 (**en segundos**).
- **L385–L386** `Delta = 0`, `corr = 0` — se anota que no hubo regresión.

### 6.5 Rango de la regresión y guardado de la fila (L388–L395)

- **L388–L392** `if Delta != 0: if Delta <= 0.01: taumax = 10 * Delta else: taumax = 0.2` — calcula el rango de retardos que se usó en la regresión (10 Δ para Δ chicos, 0,2 s para Δ grandes). Es un resto de la interfaz gráfica: **en este script `taumax` no se usa** después.
- **L395** `RunningFactor[z, :] = [z*runstep, Phi0, tau1*1000, phi1, 2 *width*1000, taue, corr]` — llena la fila `z`: tiempo de inicio (`z·runstep`), Φ(0) en dB, τ1 en **ms** (`·1000`), φ1, **Wφ(0) = 2·semiancho** en ms, τe, y `corr` (el R de la regresión).

## 7. Guardar (L397–L400)

- **L397** `filename = file.replace('.wav', f'_{int_val*1000}_{tmax*1000}_{runstep*1000}_acf.xls')` — arma el nombre de salida cambiando `.wav` por `_1000.0_200.0_100.0_acf.xls` (los parámetros en ms; salen con un decimal porque son decimales). Distingue mayúsculas: un `.WAV` no se reemplaza.
- **L398** `np.savetxt(filename, RunningFactor, delimiter='\t', header='…', comments='')` — guarda la tabla como texto separado por tabuladores (por eso Excel lo abre aunque no sea un `.xls` real). `header` es la primera línea con los nombres de columna; `comments=''` evita que numpy la anteponga con `#`.
- **L400** `print('ACF parameters have been saved.')` — avisa en la consola.

---

## Observaciones sobre el código (anotadas al leerlo; no afectan los usos normales)

1. **L143–L144** son código muerto (después de un `break`): en cuadros con φ1 ≤ 0,1 `Delta` y `corr` no se actualizan. **Probado:** con ruido blanco puro (φ1 < 0,1 ya en el primer cuadro) el script **se detiene** con `NameError: name 'Delta' is not defined` (L388). Si antes hubo un cuadro con regresión, no falla y se arrastran los valores de ese cuadro.
2. **Unidades de τe:** en el camino de regresión (L160 y siguientes) τe sale en **milisegundos**; en los dos caminos de respaldo (L141 y L383) sale en **segundos**. Como la columna se titula `taue[ms]`, en esos cuadros el número está en otra unidad. **Probado** con un ruido pasa-bajos seguido de ruido blanco: los cuadros con regresión dan, por ejemplo, `94.9` (ms) y los de respaldo `3.4e-04` (segundos, es decir 0,34 ms); en esos cuadros `Corr = 0`, que es la marca para reconocerlos. El MATLAB original (`calculatetaue.m`) hace lo mismo. Esta implementación en Python devuelve siempre ms.
3. **L97** el bucle no llega a la última fila del normalizador (queda en 0) → `divide by zero` en L103.
4. **L120 y L134:** si φ nunca cruza por 0 o por 0,5, `tg`/`tg2` quedan con el valor del cuadro anterior sin avisar.
5. **L28** supone WAV de 16 bits.
6. **L36** (`tv`) y **L388–L392** (`taumax`) se calculan pero no se usan.
7. **L162–L163** el `if … size == 1` siempre se cumple (ver explicación arriba).
