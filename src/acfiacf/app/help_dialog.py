"""Ventana de definiciones de cada factor."""
from PyQt6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout

from . import theme

DEFINITIONS = (
    ("ACF: un oído", (
        ("φ(τ)", "ACF normalizada (NACF) de la ventana de duración 2T. Vale 1 en τ = 0."),
        ("τ1", "Retardo del primer pico mayor de la NACF, después del primer cruce por cero y hasta τ1 máx. Se relaciona con el tono percibido, cuya frecuencia es 1/τ1."),
        ("φ1", "Amplitud de ese pico. Cuanto mayor, más marcada es la periodicidad, es decir, más fuerte el tono percibido."),
        ("Wφ(0)", "Ancho del pico en el origen: el doble del retardo en que φ cae por debajo de 0,5. Es menor cuanto más energía hay en los agudos."),
        ("τe", "Duración efectiva: retardo en que la envolvente de la NACF cae a −10 dB (φ = 0,1). Sale de una recta de regresión sobre los máximos de 10·log10|φ| (Sato y Wu 2011). Si no hay picos por encima de 0,1, se toma la definición directa. Es la serie con todas las ventanas."),
        ("τe (R ≥ Rmín)", "La misma serie, sólo con las ventanas cuya regresión tiene R mayor o igual a Rmín."),
        ("τe directo", "Primer retardo en que φ cae por debajo de 0,1, sin regresión, en todas las ventanas."),
        ("τe Kato", "Recta sobre los picos en múltiplos de τ1 hasta −5 dB y 50 ms (Kato et al. 2006). No tiene referencia en el MATLAB de Sato."),
        ("L", "Nivel de la ventana, en dB re 20 µPa con calibración y en dBFS sin ella."),
    )),
    ("IACF: los dos oídos", (
        ("IACC", "Máximo de la correlación cruzada interaural normalizada dentro de ±1 ms. Cuanto menor, mayor la sensación de difusión."),
        ("τIACC", "Retardo de ese máximo. Se relaciona con la dirección horizontal. Acá τIACC < 0 si se retarda el oído derecho, como en el software de Sato; el libro de Soeta usa la contraria."),
        ("WIACC", "Ancho del pico a 0,9·IACC. Se relaciona con el ancho aparente de la fuente."),
        ("LL", "Nivel binaural: media geométrica de las energías de los dos oídos."),
        ("Grabación mono", "Se calcula sólo la ACF. La IACF compara los dos oídos, así que su pestaña queda deshabilitada."),
    )),
    ("Variabilidad", (
        ("Rango", "Máximo menos mínimo de la serie."),
        ("P10, P90", "Percentiles comunes de la serie: el 10 % y el 90 % de las ventanas quedan por debajo. Por eso P90 > P10; no son niveles excedidos como L10 y L90."),
        ("P90−P10", "Diferencia entre los dos percentiles (Hermida 2019). Es menos sensible a los valores extremos que el rango."),
        ("L y R", "Cada estadístico de la columna es el promedio del de L y el de R, no el estadístico de una serie promediada."),
    )),
    ("Ventana", (
        ("s, 2T", "Centro y duración de la ventana (Soeta 2015, ec. 3.2 y 3.3)."),
        ("(τe)min", "Menor τe de los dos oídos, con todas las ventanas o sólo con R ≥ Rmín."),
        ("(2T)r", "Duración recomendada de la ventana: 30·(τe)min (Soeta 2015, ec. 3.6)."),
        ("Long Term", "Factores con una sola ventana que abarca todo el tramo."),
    )),
)


class DefinitionsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Definiciones")
        self.resize(620, 620)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        browser.setHtml(self._html())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(browser)

    @staticmethod
    def _html():
        parts = [f"<style>td {{ padding: 3px 8px 5px 0; vertical-align: top; }} "
                 f"td.k {{ font-weight: 600; white-space: nowrap; }} h4 {{ margin: 12px 0 4px 0; color: {theme.ACCENT}; }}</style>"]
        for title, rows in DEFINITIONS:
            parts.append(f"<h4>{title}</h4><table cellspacing='0'>")
            for key, text in rows:
                text = text.replace("<", "&lt;")
                parts.append(f"<tr><td class='k'>{key}</td><td>{text}</td></tr>")
            parts.append("</table>")
        return "".join(parts)
