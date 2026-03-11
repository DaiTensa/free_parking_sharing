data "azurerm_client_config" "current" {}

# Module Resource Group
module "resource_group" {
  source = "../../modules/resource_group"

  name        = "${var.project_prefix}-rg"
  location    = var.location
  environment = var.environment
  created_by  = var.created_by

  additional_tags = {
    CostCenter = "Engineering"
    Owner      = "DevOps"
  }
}

# Module Networking
module "networking" {
  source = "../../modules/networking"

  resource_group_name = module.resource_group.name
  location            = var.location
  vnet_name           = "${var.project_prefix}-vnet"
  vnet_address_space  = ["10.0.0.0/16"]
  environment         = var.environment
  created_by          = var.created_by

  # Les subnets utilisent les valeurs par défaut du module
  # apps: 10.0.1.0/24
  # nominatim: 10.0.2.0/24
}

# Module Monitoring
module "monitoring" {
  source = "../../modules/monitoring"

  resource_group_name = module.resource_group.name
  location            = var.location
  log_analytics_name  = "${var.project_prefix}-logs"
  retention_in_days   = 30 # Dev: 30 jours (minimum Azure)
  environment         = var.environment
  created_by          = var.created_by
  alert_email         = var.alert_email
  nominatim_vm_id     = module.vm_nominatim.vm_id
  subscription_id     = data.azurerm_client_config.current.subscription_id
}

# Module Key Vault
module "key_vault" {
  source = "../../modules/key_vault"

  resource_group_name       = module.resource_group.name
  location                  = var.location
  key_vault_name            = "${var.project_prefix}-kv"
  tenant_id                 = data.azurerm_client_config.current.tenant_id
  environment               = var.environment
  created_by                = var.created_by
  enable_rbac_authorization = true
}

# Module Database
module "database" {
  source = "../../modules/database"

  resource_group_name        = module.resource_group.name
  location                   = var.location
  server_name                = "${var.project_prefix}-db"
  database_name              = "parking"
  administrator_login        = "pgadmin"
  administrator_password     = module.key_vault.db_password
  sku_name                   = "B_Standard_B1ms" # Dev: Burstable
  storage_mb                 = 32768             # 32 GB (minimum Azure)
  backup_retention_days      = 7                 # 7 jours (minimum Azure)
  subnet_id                  = module.networking.subnet_ids["apps"]
  log_analytics_workspace_id = module.monitoring.log_analytics_workspace_id
  environment                = var.environment
  created_by                 = var.created_by
  allow_dev_ip               = var.dev_ip_address
}

# Module Data Lake
module "data_lake" {
  source = "../../modules/data_lake"

  resource_group_name           = module.resource_group.name
  location                      = var.location
  storage_account_name          = var.storage_account_name # Unique globalement, 3-24 char
  account_tier                  = "Standard"
  replication_type              = "LRS" # Dev: Locally Redundant
  managed_identity_principal_id = module.key_vault.managed_identity_principal_id
  log_analytics_workspace_id    = module.monitoring.log_analytics_workspace_id
  environment                   = var.environment
  created_by                    = var.created_by
  containers                    = ["bronze", "silver", "gold"]
  enable_rbac                   = false # Désactivé: compte Contributor (nécessite Owner)
}

# Module Compute
module "compute" {
  source = "../../modules/compute"

  resource_group_name        = module.resource_group.name
  location                   = var.location
  container_registry_name    = "freeparkingdevacr" # Unique globalement, 5-50 char
  container_app_env_name     = "${var.project_prefix}-env"
  log_analytics_workspace_id = module.monitoring.log_analytics_workspace_id
  subnet_id                  = module.networking.subnet_ids["apps"]
  managed_identity_id        = module.key_vault.managed_identity_id
  key_vault_uri              = module.key_vault.key_vault_uri
  database_fqdn              = module.database.server_fqdn
  database_name              = module.database.database_name
  database_password          = module.key_vault.db_password
  environment                = var.environment
  created_by                 = var.created_by
  acr_sku            = "Basic"
  deploy_backend_app = var.deploy_apps # Phase 3
  jwt_secret_key     = random_password.jwt_secret.result

  # Streamlit
  deploy_streamlit = var.deploy_apps # Phase 3
  nominatim_url    = "http://${module.networking.nominatim_public_ip_address}:8080"
}

# --- NOUVELLE ARCHITECTURE IAAS : NOMINATIM VM ---

# Generation d'une paire de cles SSH pour la VM Nominatim
resource "tls_private_key" "vm_ssh" {
  algorithm = "RSA"
  rsa_bits  = 4096
}

# Generation d'un secret JWT aleatoire pour signer les tokens du Backend API
resource "random_password" "jwt_secret" {
  length  = 64
  special = false
}

# Module VM Nominatim Dédiée
module "vm_nominatim" {
  source = "../../modules/vm_nominatim"

  resource_group_name  = module.resource_group.name
  location             = var.location
  env_prefix           = var.project_prefix
  subnet_id            = module.networking.subnet_ids["nominatim"]
  public_ip_id         = module.networking.nominatim_public_ip_id
  admin_ssh_public_key = tls_private_key.vm_ssh.public_key_openssh
  nominatim_password   = module.key_vault.nominatim_password
  storage_account_name = module.data_lake.storage_account_name
  storage_account_key  = module.data_lake.storage_account_key
}


# Module RBAC - Gouvernance des acces par groupes Entra ID (C21)
module "rbac" {
  source = "../../modules/rbac"

  project_prefix        = "${var.project_prefix}-${var.environment}"
  storage_account_id    = module.data_lake.storage_account_id
  key_vault_id          = module.key_vault.key_vault_id
  container_registry_id = module.compute.container_registry_id
}
