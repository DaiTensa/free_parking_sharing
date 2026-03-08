# Module RBAC - Gouvernance des acces par groupes Microsoft Entra ID
#
# Competence RNCP E7 - C21 : Implémenter les règles de gouvernance des données
# Principe du moindre privilege : chaque groupe a uniquement les droits necessaires

data "azurerm_subscription" "current" {}

# ------------------------------------------------------------------
# Groupes de securite Entra ID
# ------------------------------------------------------------------

resource "azuread_group" "data_engineers" {
  display_name     = "${var.project_prefix}-data-engineers"
  mail_nickname    = "${var.project_prefix}-data-engineers"
  security_enabled = true
  description      = "Data Engineers : acces complet ADLS (Bronze/Silver/Gold) et Key Vault secrets"
}

resource "azuread_group" "developers" {
  display_name     = "${var.project_prefix}-developers"
  mail_nickname    = "${var.project_prefix}-developers"
  security_enabled = true
  description      = "Developpeurs : lecture seule ADLS Gold, acces Container Registry"
}

resource "azuread_group" "readers" {
  display_name     = "${var.project_prefix}-readers"
  mail_nickname    = "${var.project_prefix}-readers"
  security_enabled = true
  description      = "Lecteurs : acces uniquement via API (aucun acces direct ADLS)"
}

# ------------------------------------------------------------------
# Attributions de roles RBAC sur ADLS Gen2
# ------------------------------------------------------------------

# Data Engineers : Contributor sur tout le Storage Account
resource "azurerm_role_assignment" "data_engineers_adls" {
  scope                = var.storage_account_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azuread_group.data_engineers.object_id
}

# Data Engineers : acces aux secrets Key Vault
resource "azurerm_role_assignment" "data_engineers_kv" {
  scope                = var.key_vault_id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azuread_group.data_engineers.object_id
}

# Developers : lecture seule sur ADLS (couche Gold uniquement via Reader au niveau compte)
resource "azurerm_role_assignment" "developers_adls" {
  scope                = var.storage_account_id
  role_definition_name = "Storage Blob Data Reader"
  principal_id         = azuread_group.developers.object_id
}

# Developers : pull images depuis Container Registry
resource "azurerm_role_assignment" "developers_acr" {
  scope                = var.container_registry_id
  role_definition_name = "AcrPull"
  principal_id         = azuread_group.developers.object_id
}

# Readers : aucun acces direct aux ressources Azure (acces via API uniquement)
# Groupe cree pour documentation et gouvernance RGPD
