# RC4-TRANSFERT-UX-1

Restaure deux comportements opératoires V9 : le ZIP joint au presse-papiers porte l'identifiant intégral (SEL-…zip, ENR-…zip) et le bouton du poste devient vert après copie Windows confirmée. Un échec apparaît en orange, avec les instructions manuelles. Un nom identique est affiché dans la carte et proposé au téléchargement.

Le ZIP interne mission.zip reste intact. Un alias byte-identique est conservé dans station/transfers/ pour permettre le collage différé. Un alias altéré est refusé. Le nom de retour et le manifeste restent inchangés. Aucun paquet ouvert ne doit être régénéré.

Le succès est mémorisé dans les métadonnées du poste pour la mission courante, distinct de SENT : la copie ne prouve pas la transmission à ChatGPT. La prochaine mission n'hérite pas du vert. Le presse-papiers peut avoir changé depuis une copie réussie. Le bouton Marquer transmis reste explicite.

La copie Windows native reste à confirmer sur le poste réel. Tests unitaires avec primitive Win32 simulée, HTTP réel sur collection synthétique et interface Chromium testée hors navigation réseau (HTML de Station et pont de test local).
