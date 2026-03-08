"""
Module RBAC - Gouvernance des acces par groupes Microsoft Entra ID

Cree 3 groupes de securite et applique les roles RBAC sur ADLS Gen2 :
  - freeparking-data-engineers : Contributor ADLS (lire + ecrire toutes couches)
  - freeparking-developers      : Reader ADLS (lecture seule, couche Gold uniquement)
  - freeparking-readers         : Aucun acces direct ADLS (acces via API uniquement)

Competence RNCP E7 - C21 : Implémenter les règles de gouvernance des données
"""
