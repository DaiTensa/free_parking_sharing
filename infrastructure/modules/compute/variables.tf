variable "resource_group_name" {
  description = "Nom du Resource Group"
  type        = string
}

variable "location" {
  description = "Localisation Azure"
  type        = string
}

variable "container_registry_name" {
  description = "Nom du Container Registry (doit être unique globalement)"
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9]{5,50}$", var.container_registry_name))
    error_message = "Le nom doit contenir uniquement des lettres minuscules et chiffres, 5-50 caractères"
  }
}

variable "container_app_env_name" {
  description = "Nom du Container App Environment"
  type        = string
}

variable "log_analytics_workspace_id" {
  description = "ID du Log Analytics Workspace"
  type        = string
}

variable "subnet_id" {
  description = "ID du subnet pour Container Apps"
  type        = string
}

variable "managed_identity_id" {
  description = "ID de la Managed Identity"
  type        = string
}

variable "key_vault_uri" {
  description = "URI du Key Vault"
  type        = string
}

variable "database_fqdn" {
  description = "FQDN du serveur PostgreSQL"
  type        = string
}

variable "database_name" {
  description = "Nom de la base de données"
  type        = string
}

variable "database_password" {
  description = "Password PostgreSQL (sensible)"
  type        = string
  sensitive   = true
}

variable "environment" {
  description = "Environnement (dev, staging, prod)"
  type        = string
}

variable "created_by" {
  description = "Nom du créateur des ressources"
  type        = string
  default     = ""
}

variable "acr_sku" {
  description = "SKU du Container Registry"
  type        = string
  default     = "Basic"
  validation {
    condition     = contains(["Basic", "Standard", "Premium"], var.acr_sku)
    error_message = "SKU doit être Basic, Standard ou Premium"
  }
}

variable "deploy_backend_app" {
  description = "Déployer l'application backend (false pour juste créer l'infrastructure)"
  type        = bool
  default     = false
}

variable "backend_image" {
  description = "Image Docker du backend (ex: myacr.azurecr.io/backend:latest)"
  type        = string
  default     = ""
}

variable "nominatim_url" {
  description = "URL of Nominatim API"
  type        = string
}

# Variables Streamlit
variable "deploy_streamlit" {
  description = "Deployer le frontend Streamlit Container App"
  type        = bool
  default     = false
}

variable "backend_url" {
  description = "URL du backend API (utilise si deploy_backend_app = false)"
  type        = string
  default     = ""
}

variable "jwt_secret_key" {
  description = "Cle secrete JWT pour signer les tokens (generee par Terraform)"
  type        = string
  sensitive   = true
}
