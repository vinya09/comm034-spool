variable "prefix" { type = string }
variable "region" { type = string }
variable "group" { type = string }

resource "azurerm_storage_account" "studio" {
  name                             = var.prefix
  location                         = var.region
  resource_group_name              = var.group
  account_tier                     = "Standard"
  account_replication_type         = "LRS"
  min_tls_version                  = "TLS1_2"
  allow_nested_items_to_be_public  = false
  cross_tenant_replication_enabled = false
}
resource "azurerm_storage_table" "profiles" {
  name                 = "CopyV1"
  storage_account_name = azurerm_storage_account.studio.name
}
resource "azurerm_storage_container" "private" {
  for_each              = toset(["builds", "shelf"])
  name                  = each.value
  storage_account_id    = azurerm_storage_account.studio.id
  container_access_type = "private"
}
resource "azurerm_user_assigned_identity" "editor" {
  name                = "desk-${var.prefix}"
  resource_group_name = var.group
  location            = var.region
}
resource "azurerm_role_assignment" "editor" {
  for_each                         = toset(["Storage Blob Data Contributor", "Storage Table Data Contributor"])
  scope                            = azurerm_storage_account.studio.id
  principal_id                     = azurerm_user_assigned_identity.editor.principal_id
  role_definition_name             = each.value
  skip_service_principal_aad_check = true
}
output "scope" { value = azurerm_storage_account.studio.id }
output "account" { value = azurerm_storage_account.studio.name }
output "editor" { value = azurerm_user_assigned_identity.editor.id }
output "client" { value = azurerm_user_assigned_identity.editor.client_id }
output "packages" {
  value = "${azurerm_storage_account.studio.primary_blob_endpoint}${azurerm_storage_container.private["builds"].name}"
}
