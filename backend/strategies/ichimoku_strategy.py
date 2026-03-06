"""
Stratégie Ichimoku Cloud (Nuage d'Ichimoku)

Système d'analyse complet inventé par le journaliste japonais Goichi Hosoda en 1969.
Publié après 30 ans de recherche. "Ichimoku Kinko Hyo" = "Équilibre du marché en un coup d'œil".

Signal principal : croisement Tenkan/Kijun confirmé par la position du prix
par rapport au nuage de Kumo.
"""
from .base import BaseStrategy, Signal
from ..indicators import ichimoku as calc_ichimoku


class IchimokuStrategy(BaseStrategy):
    name = "Ichimoku Cloud (5 lignes)"
    description = "Système japonais à 5 composantes : nuage de support/résistance + croisements de tendance."
    long_description = """
Créé par Goichi Hosoda après 30 ans de recherche (publié en 1969), l'Ichimoku est
l'un des indicateurs les plus complets et respectés au monde.

**Les 5 composantes :**

1. **Tenkan-sen** (ligne de conversion) : (max_9 + min_9) / 2
   → Tendance courte terme. Réagit vite aux mouvements.

2. **Kijun-sen** (ligne de base) : (max_26 + min_26) / 2
   → Tendance moyen terme. Support/résistance clé.

3. **Senkou Span A** (bord du nuage 1) : (Tenkan + Kijun) / 2
   → Premier bord du nuage de Kumo.

4. **Senkou Span B** (bord du nuage 2) : (max_52 + min_52) / 2
   → Second bord, plus lent. Support/résistance fort.

5. **Chikou Span** (ligne retardée) : prix actuel décalé 26 bougies en arrière
   → Confirme la cohérence de la tendance actuelle avec le passé.

**Le nuage (Kumo) :**
- Zone entre Senkou A et Senkou B
- Prix **au-dessus** du nuage → tendance HAUSSIÈRE
- Prix **en-dessous** → tendance BAISSIÈRE
- Prix **dans** le nuage → INDÉCISION (éviter)
- Nuage **épais** → support/résistance fort

**Signaux de cette stratégie :**
- **TK Cross haussier** : Tenkan passe au-dessus de Kijun + prix au-dessus du nuage → BUY
- **TK Cross baissier** : Tenkan passe en-dessous de Kijun + prix en-dessous du nuage → SELL

**Avantages :**
- Multi-composantes : tendance + momentum + support/résistance en un seul graphique
- Réduit les faux signaux grâce aux confirmations croisées
- Le nuage anticipe les zones clés

**Limites :**
- Conçu pour marché japonais 6j/semaine (paramètres à adapter pour crypto 24h/7j)
- Nécessite beaucoup de données (~100 bougies minimum)
- Retard inhérent aux moyennes longues
"""

    param_definitions = [
        {
            "name": "tenkan_period",
            "label": "Tenkan (conversion)",
            "min": 5, "max": 20, "default": 9, "step": 1,
            "description": (
                "Période de la ligne de conversion (court terme). Valeur d'origine : 9. "
                "Crypto 24h/7j : certains utilisent 10. Réduire = plus réactif."
            ),
        },
        {
            "name": "kijun_period",
            "label": "Kijun (base)",
            "min": 15, "max": 52, "default": 26, "step": 1,
            "description": (
                "Période de la ligne de base (moyen terme). Valeur d'origine : 26. "
                "C'est aussi le décalage du nuage. Crypto : certains utilisent 30."
            ),
        },
        {
            "name": "senkou_b_period",
            "label": "Senkou B (nuage lent)",
            "min": 40, "max": 104, "default": 52, "step": 2,
            "description": (
                "Période du bord lent du nuage. Valeur d'origine : 52 (2 mois japonais). "
                "Recommandé : toujours = 2 × kijun_period. Crypto : 60."
            ),
        },
        {
            "name": "require_cloud",
            "label": "Confirmation nuage",
            "min": 0, "max": 1, "default": 1, "step": 1,
            "description": (
                "1 = signal valide seulement si prix au-dessus/en-dessous du nuage (plus prudent). "
                "0 = seul le TK Cross suffit (plus de signaux, moins filtrés)."
            ),
        },
    ]

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        if highs is None or lows is None:
            return Signal(action="hold", reason="Ichimoku nécessite les données High/Low.")

        tenkan_p = self.params["tenkan_period"]
        kijun_p = self.params["kijun_period"]
        senkou_b_p = self.params["senkou_b_period"]
        require_cloud = bool(self.params["require_cloud"])

        result = calc_ichimoku(highs, lows, closes, tenkan_p, kijun_p, senkou_b_p)
        tenkan = result["tenkan"]
        kijun = result["kijun"]
        senkou_a = result["senkou_a"]
        senkou_b = result["senkou_b"]
        close_26_ago = result["close_26_ago"]

        curr_t = tenkan[-1]
        curr_k = kijun[-1]
        prev_t = tenkan[-2] if len(tenkan) > 1 else None
        prev_k = kijun[-2] if len(kijun) > 1 else None
        curr_sa = senkou_a[-1]
        curr_sb = senkou_b[-1]
        price = closes[-1]
        chikou_ref = close_26_ago[-1]

        if curr_t is None or curr_k is None or prev_t is None or prev_k is None:
            return Signal(
                action="hold",
                reason="Pas assez de données pour l'Ichimoku (minimum ~100 bougies recommandé).",
                indicator_values={"tenkan": curr_t, "kijun": curr_k},
            )

        # Position par rapport au nuage
        cloud_top = None
        cloud_bottom = None
        above_cloud = False
        below_cloud = False
        in_cloud = False

        if curr_sa is not None and curr_sb is not None:
            cloud_top = max(curr_sa, curr_sb)
            cloud_bottom = min(curr_sa, curr_sb)
            above_cloud = price > cloud_top
            below_cloud = price < cloud_bottom
            in_cloud = cloud_bottom <= price <= cloud_top

        cloud_txt = ""
        if cloud_top is not None:
            if above_cloud:
                cloud_txt = f"Prix au-dessus du nuage ({cloud_bottom:.2f}–{cloud_top:.2f}). "
            elif below_cloud:
                cloud_txt = f"Prix en-dessous du nuage ({cloud_bottom:.2f}–{cloud_top:.2f}). "
            else:
                cloud_txt = f"Prix dans le nuage — zone d'indécision ({cloud_bottom:.2f}–{cloud_top:.2f}). "

        # Confirmation Chikou
        chikou_bullish = chikou_ref is not None and price > chikou_ref
        chikou_bearish = chikou_ref is not None and price < chikou_ref

        # Croisements TK
        tk_bullish_cross = (prev_t <= prev_k) and (curr_t > curr_k)
        tk_bearish_cross = (prev_t >= prev_k) and (curr_t < curr_k)

        if tk_bullish_cross:
            if require_cloud and not above_cloud:
                return Signal(
                    action="hold",
                    reason=(
                        f"TK Cross haussier (Tenkan {curr_t:.2f} > Kijun {curr_k:.2f}) "
                        f"mais le prix n'est PAS au-dessus du nuage — signal filtré. {cloud_txt}"
                        f"Attendre que le prix franchisse le nuage pour valider."
                    ),
                    indicator_values={"tenkan": curr_t, "kijun": curr_k, "cloud_top": cloud_top},
                )
            chikou_txt = "✅ Chikou confirme." if chikou_bullish else "⚠️ Chikou sans confirmation."
            return Signal(
                action="buy",
                reason=(
                    f"Ichimoku TK Cross HAUSSIER : Tenkan ({curr_t:.2f}) vient de croiser "
                    f"au-dessus du Kijun ({curr_k:.2f}). {cloud_txt}{chikou_txt} "
                    f"Signal d'entrée long selon la méthode Ichimoku."
                ),
                strength=0.85 if (above_cloud and chikou_bullish) else 0.6,
                indicator_values={"tenkan": curr_t, "kijun": curr_k, "cloud_top": cloud_top},
            )

        if tk_bearish_cross:
            if require_cloud and not below_cloud:
                return Signal(
                    action="hold",
                    reason=(
                        f"TK Cross baissier (Tenkan {curr_t:.2f} < Kijun {curr_k:.2f}) "
                        f"mais le prix n'est PAS en-dessous du nuage — signal filtré. {cloud_txt}"
                        f"Attendre que le prix passe sous le nuage."
                    ),
                    indicator_values={"tenkan": curr_t, "kijun": curr_k, "cloud_bottom": cloud_bottom},
                )
            chikou_txt = "✅ Chikou confirme." if chikou_bearish else "⚠️ Chikou sans confirmation."
            return Signal(
                action="sell",
                reason=(
                    f"Ichimoku TK Cross BAISSIER : Tenkan ({curr_t:.2f}) vient de croiser "
                    f"en-dessous du Kijun ({curr_k:.2f}). {cloud_txt}{chikou_txt} "
                    f"Signal de sortie selon la méthode Ichimoku."
                ),
                strength=0.85 if (below_cloud and chikou_bearish) else 0.6,
                indicator_values={"tenkan": curr_t, "kijun": curr_k, "cloud_bottom": cloud_bottom},
            )

        # Pas de croisement → maintien de la tendance
        tk_pos = "au-dessus" if curr_t > curr_k else "en-dessous"
        trend = "HAUSSIÈRE" if curr_t > curr_k else "BAISSIÈRE"
        return Signal(
            action="hold",
            reason=(
                f"Tenkan ({curr_t:.2f}) est {tk_pos} du Kijun ({curr_k:.2f}) — tendance {trend}. "
                f"{cloud_txt}Pas de croisement TK — maintien de la position."
            ),
            indicator_values={"tenkan": curr_t, "kijun": curr_k},
        )
