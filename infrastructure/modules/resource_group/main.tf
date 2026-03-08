resource "azurerm_resource_group" "rg" {
  name     = var.name
  location = var.location

  tags = merge(
    {
      Environment = var.environment
      ManagedBy   = "Terraform"
      Project     = "FreeParkingSharing"
      CreatedBy   = var.created_by
    },
    var.additional_tags
  )
}
