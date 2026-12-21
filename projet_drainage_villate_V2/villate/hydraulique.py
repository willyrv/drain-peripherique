"""Calculs hydrauliques et altimétriques élémentaires (unités SI : m, m/m, m3/s sauf mention).

Toutes les fonctions sont pures et testées (07_verification/tests/test_hydraulique.py).
Les mêmes formules sont réimplémentées dans l'application web (06_webapp/public/js/calc.js) et
vérifiées contre les mêmes cas de test (07_verification/tests/cas_calcul.json).
"""
import math

G = 9.81


def pente(z_amont, z_aval, longueur):
    """Pente = (fil d'eau amont - fil d'eau aval) / longueur horizontale. Positive = écoulement vers l'aval."""
    if longueur <= 0:
        raise ValueError("longueur horizontale nulle ou négative")
    return (z_amont - z_aval) / longueur


def fil_eau_aval(z_amont, longueur, pente_m_m):
    return z_amont - pente_m_m * longueur


def propager_fils_eau(tn, longueurs, z_depart, pente_min, profondeur_min, chutes=None):
    """Propage les fils d'eau de l'amont vers l'aval.

    tn : cotes TN aux nœuds [n] ; longueurs : [n-1] ; z_depart : fil d'eau au 1er nœud.
    Au nœud i : z_i = min(z_{i-1} - chute_{i-1} - pente_min * L, TN_i - profondeur_min).
    Retourne la liste des fils d'eau d'ENTRÉE à chaque nœud et la liste des sorties.
    """
    chutes = chutes or [0.0] * len(tn)
    z_in = [z_depart]
    z_out = [z_depart - chutes[0]]
    for i, L in enumerate(longueurs, start=1):
        z = min(z_out[-1] - pente_min * L, tn[i] - profondeur_min)
        z_in.append(z)
        z_out.append(z - chutes[i])
    return z_in, z_out


def section_pleine(d_int):
    return math.pi * d_int ** 2 / 4


def manning_strickler_plein(d_int, pente_m_m, K):
    """Débit à pleine section (m3/s) : Q = K * A * Rh^(2/3) * sqrt(I), Rh = D/4, régime uniforme."""
    if pente_m_m <= 0:
        return 0.0
    A = section_pleine(d_int)
    return K * A * (d_int / 4) ** (2 / 3) * math.sqrt(pente_m_m)


def remplissage_partiel(d_int, pente_m_m, K, q):
    """Hauteur d'eau relative y/D et vitesse pour un débit q (m3/s), par dichotomie sur l'angle mouillé."""
    if q <= 0:
        return 0.0, 0.0
    # la courbe Q(theta) passe par un maximum vers y/D = 0,94 : on cherche dans [0, theta_max]
    def Q(theta):
        A = d_int ** 2 / 8 * (theta - math.sin(theta))
        P = d_int * theta / 2
        return K * A * (A / P) ** (2 / 3) * math.sqrt(pente_m_m), A

    thetas = [i / 1000 * 2 * math.pi for i in range(1, 1001)]
    tmax = max(thetas, key=lambda t: Q(t)[0])
    qmax = Q(tmax)[0]
    if q > qmax:
        return float("inf"), float("nan")  # mise en charge
    lo, hi = 1e-6, tmax
    for _ in range(100):
        mid = (lo + hi) / 2
        if Q(mid)[0] < q:
            lo = mid
        else:
            hi = mid
    th = (lo + hi) / 2
    y = d_int / 2 * (1 - math.cos(th / 2))
    _, A = Q(th)
    return y / d_int, q / A


def debit_rationnel(C, i_mm_h, A_m2):
    """Méthode rationnelle Q = C·i·A (ruissellement de surface), en m3/s."""
    return C * (i_mm_h / 1000 / 3600) * A_m2


def debit_drain_ordre_grandeur(k_m_s, gradient, hauteur_m, longueur_m):
    """Ordre de grandeur du débit d'un drain de sol (Darcy, écoulement 2D simplifié, deux côtés) :
    q ≈ 2 · k · i · h · L. Ne PAS confondre avec le ruissellement (dépend du sol, de la nappe, de l'étendue)."""
    return 2 * k_m_s * gradient * hauteur_m * longueur_m


def debit_fuite(l_s_ha, surface_m2):
    """Débit de fuite réglementaire indicatif (L/s) — valeur de référence, pas une autorisation."""
    return l_s_ha * surface_m2 / 10000


def volume_tampon_simplifie(q_entree_m3s, q_fuite_m3s, duree_s):
    """Volume (m3) à stocker si un débit constant q_entree dépasse q_fuite pendant duree_s (borne simple)."""
    return max(0.0, (q_entree_m3s - q_fuite_m3s) * duree_s)


def faisabilite_gravitaire(z_arrivee_requise, z_fe_collecteur, incertitude=0.0):
    """Compare la cote d'arrivée du branchement au fil d'eau du collecteur public.

    Retourne (statut, marge) ; statut ∈ {'INCONNU', 'FAVORABLE_SOUS_RESERVE', 'INDETERMINE', 'DEFAVORABLE'}.
    Une marge positive inférieure à l'incertitude reste « INDETERMINE ». Jamais de statut « conforme ».
    """
    if z_fe_collecteur is None or (isinstance(z_fe_collecteur, float) and math.isnan(z_fe_collecteur)):
        return "INCONNU", None
    marge = z_arrivee_requise - z_fe_collecteur
    if marge > incertitude:
        return "FAVORABLE_SOUS_RESERVE", marge
    if marge >= -incertitude:
        return "INDETERMINE", marge
    return "DEFAVORABLE", marge


def mm(m):
    return m * 1000.0


def m(mm_):
    return mm_ / 1000.0


def volume_tranchee(longueur, largeur, profondeur):
    return longueur * largeur * profondeur


def surface_geotextile_tranchee(longueur, largeur, hauteur_enrobage):
    """Géotextile enveloppant le massif drainant : périmètre (2h + 2l, recouvrement compris à part) × longueur."""
    return longueur * (2 * hauteur_enrobage + 2 * largeur)
