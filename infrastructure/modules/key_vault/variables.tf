variable "resource_group_name" {
  description = "Nom du Resource Group"
  type        = string
}

variable "location" {
  description = "Localisation Azure"
  type        = string
}

variable "key_vault_name" {
  description = "Nom du Key Vault (doit etre unique globalement)"
  type        = string
}

variable "tenant_id" {
  description = "Azure AD Tenant ID"
  type        = string
}

variable "environment" {
  description = "Environnement (dev, staging, prod)"
  type        = string
}

variable "created_by" {
  description = "Nom du createur des ressources"
  type        = string
  default     = ""
}

variable "enable_rbac_authorization" {
  description = "Utiliser RBAC plutot que les Access Policies"
  type        = bool
  default     = true
}

