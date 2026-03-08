# Managed Identity pour les applications
resource "azurerm_user_assigned_identity" "app_identity" {
  name                = "${var.environment}-app-identity"
  location            = var.location
  resource_group_name = var.resource_group_name

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}

# Data source pour l'utilisateur courant
data "azurerm_client_config" "current" {}

# Key Vault
resource "azurerm_key_vault" "kv" {
  name                       = var.key_vault_name
  location                   = var.location
  resource_group_name        = var.resource_group_name
  tenant_id                  = var.tenant_id
  sku_name                   = "standard"
  soft_delete_retention_days = 7
  purge_protection_enabled   = false
  enable_rbac_authorization  = var.enable_rbac_authorization

  network_acls {
    default_action = "Allow"
    bypass         = "AzureServices"
  }

  # Ignorer les changements de RBAC authorization (nécessite Owner pour modifier)
  lifecycle {
    ignore_changes = [enable_rbac_authorization]
  }

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}

# Access Policy pour la Managed Identity (alternative à RBAC)
resource "azurerm_key_vault_access_policy" "app_identity" {
  key_vault_id = azurerm_key_vault.kv.id
  tenant_id    = var.tenant_id
  object_id    = azurerm_user_assigned_identity.app_identity.principal_id

  secret_permissions = [
    "Get",
    "List",
    "Set",
    "Delete",
    "Recover",
    "Backup",
    "Restore",
    "Purge"
  ]
}

# Access Policy pour l'utilisateur courant (pour créer les secrets)
resource "azurerm_key_vault_access_policy" "current_user" {
  key_vault_id = azurerm_key_vault.kv.id
  tenant_id    = data.azurerm_client_config.current.tenant_id
  object_id    = data.azurerm_client_config.current.object_id

  secret_permissions = [
    "Get",
    "List",
    "Set",
    "Delete",
    "Recover",
    "Backup",
    "Restore",
    "Purge"
  ]
}

# RBAC: Key Vault Secrets Officer pour la Managed Identity
resource "azurerm_role_assignment" "kv_secrets_officer" {
  count                = var.enable_rbac_authorization ? 1 : 0
  scope                = azurerm_key_vault.kv.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = azurerm_user_assigned_identity.app_identity.principal_id
}

# RBAC: Key Vault Secrets Officer pour l'utilisateur Terraform (compte courant)
# Necessaire en mode RBAC : les Access Policies sont ignorees
resource "azurerm_role_assignment" "kv_secrets_officer_current_user" {
  count                = var.enable_rbac_authorization ? 1 : 0
  scope                = azurerm_key_vault.kv.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id
}

# Delai pour laisser le temps au RBAC de se propager avant de creer les secrets
# Azure RBAC peut prendre 2-5 minutes a propager apres creation d'un role assignment
resource "time_sleep" "wait_for_rbac" {
  count           = var.enable_rbac_authorization ? 1 : 0
  depends_on      = [azurerm_role_assignment.kv_secrets_officer_current_user]
  create_duration = "90s"
}

# Secret: Database Password (genere aleatoirement)
resource "random_password" "db_password" {
  length           = 16
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>?"
}

resource "azurerm_key_vault_secret" "db_password" {
  name         = "db-password"
  value        = random_password.db_password.result
  key_vault_id = azurerm_key_vault.kv.id

  depends_on = [time_sleep.wait_for_rbac, azurerm_key_vault_access_policy.current_user]

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}

# Secret: Nominatim Password (genere aleatoirement)
resource "random_password" "nominatim_password" {
  length           = 16
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>?"
}

resource "azurerm_key_vault_secret" "nominatim_password" {
  name         = "nominatim-password"
  value        = random_password.nominatim_password.result
  key_vault_id = azurerm_key_vault.kv.id

  depends_on = [time_sleep.wait_for_rbac, azurerm_key_vault_access_policy.current_user]

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}

