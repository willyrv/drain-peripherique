# Macro FreeCAD : export PDF/SVG des pages TechDraw P03_A/B/C (nécessite l'interface graphique).
# Usage : ouvrir FreeCAD 1.1 > Macro > Macros... > exécuter ce fichier. (Échec en mode headless/offscreen dans
# l'environnement de génération : pas d'affichage, plugin Qt indisponible — testé le 20/12/2026.)
import os
import FreeCAD as App
import FreeCADGui as Gui
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
doc = App.openDocument(os.path.join(ROOT, "03_freecad", "Drainage_Villate.FCStd"))
doc.recompute()
import TechDrawGui
out = os.path.join(ROOT, "03_freecad", "exports")
for V in "ABC":
    page = doc.getObject(f"P03_{V}_TechDraw")
    try:
        TechDrawGui.exportPageAsPdf(page, os.path.join(out, f"P03_{V}_TechDraw_vue_plan.pdf"))
        TechDrawGui.exportPageAsSvg(page, os.path.join(out, f"P03_{V}_TechDraw_vue_plan.svg"))
        print("TD_OK", V)
    except Exception as e:
        print("TD_ERR", V, e)
App.closeDocument(doc.Name)
Gui.getMainWindow().close()
