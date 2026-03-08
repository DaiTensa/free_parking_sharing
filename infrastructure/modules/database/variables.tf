variable "resource_group_name" {
  description = "Nom du Resource Group"
  type        = string
}

variable "location" {
  description = "Localisation Azure"
  type        = string
}

variable "server_name" {
  description = "Nom du serveur PostgreSQL"
  type        = string
}

variable "database_name" {
  description = "Nom de la base de données"
  type        = string
  default     = "parking"
}

variable "administrator_login" {
  description = "Login administrateur PostgreSQL"
  type        = string
  default     = "pgadmin"
}

variable "administrator_password" {
  description = "Mot de passe administrateur (depuis Key Vault)"
  type        = string
  sensitive   = true
}

variable "sku_name" {
  description = "SKU du serveur PostgreSQL"
  type        = string
  default     = "B_Standard_B1ms" # Dev: Burstable
  validation {
    condition     = can(regex("^(B_Standard_B[124]ms|GP_Standard_D[2-9]|MO_Standard_E[2-9])", var.sku_name))
    error_message = "SKU doit être Burstable (B), General Purpose (GP), ou Memory Optimized (MO)"
  }
}

variable "storage_mb" {
  description = "Taille du stockage en MB"
  type        = number
  default     = 32768 # 32 GB pour dev
  validation {
    condition     = var.storage_mb >= 32768 && var.storage_mb <= 16777216
    error_message = "Le stockage doit être entre 32 GB (32768 MB) et 16 TB (16777216 MB)"
  }
}

variable "backup_retention_days" {
  description = "Nombre de jours de rétention des backups"
  type        = number
  default     = 7
  validation {
    condition     = var.backup_retention_days >= 7 && var.backup_retention_days <= 35
    error_message = "La rétention doit être entre 7 et 35 jours"
  }
}

variable "subnet_id" {
  description = "ID du subnet pour le Private Endpoint"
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

variable "allow_dev_ip" {
  description = "IP à autoriser pour le développement (laisser vide en production)"
  type        = string
  default     = ""
  validation {
    condition     = var.allow_dev_ip == "" || can(regex("^([0-9]{1,3}\\.){3}[0-9]{1,3}$", var.allow_dev_ip))
    error_message = "L'IP doit être au format xxx.xxx.xxx.xxx ou vide"
  }
}
