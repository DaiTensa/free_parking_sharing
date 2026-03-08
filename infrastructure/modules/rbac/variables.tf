variable "project_prefix" {
  description = "Prefixe du projet pour nommer les groupes Entra ID (ex: freeparking-dev)"
  type        = string
}

variable "storage_account_id" {
  description = "ID du Storage Account ADLS Gen2 cible des attributions RBAC"
  type        = string
}

variable "key_vault_id" {
  description = "ID du Key Vault cible des attributions RBAC"
  type        = string
}

variable "container_registry_id" {
  description = "ID du Container Registry (ACR) cible des attributions RBAC"
  type        = string
}
