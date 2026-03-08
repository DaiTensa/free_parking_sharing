variable "resource_group_name" {
  description = "Nom du Resource Group"
  type        = string
}

variable "location" {
  description = "Localisation Azure"
  type        = string
}

variable "storage_account_name" {
  description = "Nom du Storage Account (doit être unique globalement)"
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9]{3,24}$", var.storage_account_name))
    error_message = "Le nom doit contenir uniquement des lettres minuscules et chiffres, 3-24 caractères"
  }
}

variable "account_tier" {
  description = "Tier du storage account"
  type        = string
  default     = "Standard"
  validation {
    condition     = contains(["Standard", "Premium"], var.account_tier)
    error_message = "Le tier doit être Standard ou Premium"
  }
}

variable "replication_type" {
  description = "Type de réplication"
  type        = string
  default     = "LRS" # Dev: Locally Redundant Storage
  validation {
    condition     = contains(["LRS", "GRS", "RAGRS", "ZRS", "GZRS", "RAGZRS"], var.replication_type)
    error_message = "Type de réplication invalide"
  }
}

variable "managed_identity_principal_id" {
  description = "Principal ID de la Managed Identity (pour RBAC)"
  type        = string
}

variable "log_analytics_workspace_id" {
  description = "ID du Log Analytics Workspace"
  type        = string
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

variable "containers" {
  description = "Liste des conteneurs à créer (architecture Medallion)"
  type        = list(string)
  default     = ["bronze", "silver", "gold"]
}

variable "enable_rbac" {
  description = "Activer RBAC (nécessite role Owner sur la subscription)"
  type        = bool
  default     = false
}

variable "nominatim_share_quota_gb" {
  description = "Quota (en GB) pour Azure Files Share Nominatim"
  type        = number
  default     = 10
  validation {
    condition     = var.nominatim_share_quota_gb >= 5 && var.nominatim_share_quota_gb <= 100
    error_message = "Le quota doit être entre 5 et 100 GB"
  }
}
