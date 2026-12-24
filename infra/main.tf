variable "subscription" { type = string }
variable "tenant" { type = string }
variable "region" { default = "germanywestcentral" }
variable "group" { default = "rg-spool-study" }
variable "clock" { default = "0 0 */8 * * *" }

resource "random_id" "suffix" { byte_length = 5 }
resource "azurerm_resource_group" "studio" {
  name     = var.group
  location = var.region
}
locals {
  app  = "spool-${random_id.suffix.hex}"
  root = "${path.module}/.."
  files = sort(concat(
    ["copydesk.py", "index.py", "storage.py", "shelf.py", "studio.py",
    "function_app.py", "requirements.txt", "stop.txt", "host.json", "tables.sql", "report.sql"],
    tolist(fileset(local.root, "{air,templates,static}/*"))
  ))
  revision = sha256(join("", [for f in local.files : filesha256("${local.root}/${f}")]))
}
module "vault" {
  source = "./vault"
  prefix = "spool${random_id.suffix.hex}"
  region = azurerm_resource_group.studio.location
  group  = azurerm_resource_group.studio.name
}
resource "azurerm_service_plan" "radio" {
  name                = "radio-${local.app}"
  resource_group_name = azurerm_resource_group.studio.name
  location            = azurerm_resource_group.studio.location
  os_type             = "Linux"
  sku_name            = "FC1"
}
resource "azurerm_function_app_flex_consumption" "desk" {
  name                              = local.app
  resource_group_name               = azurerm_resource_group.studio.name
  location                          = azurerm_resource_group.studio.location
  service_plan_id                   = azurerm_service_plan.radio.id
  storage_container_type            = "blobContainer"
  storage_container_endpoint        = module.vault.packages
  storage_authentication_type       = "UserAssignedIdentity"
  storage_user_assigned_identity_id = module.vault.editor
  runtime_name                      = "python"
  runtime_version                   = "3.12"
  maximum_instance_count            = 40
  instance_memory_in_mb             = 2048
  https_only                        = true
  identity {
    type         = "SystemAssigned, UserAssigned"
    identity_ids = [module.vault.editor]
  }
  site_config {
    minimum_tls_version = "1.2"
  }
  app_settings = {
    SPOOL_ACCOUNT                      = module.vault.account
    SPOOL_EDITOR                       = module.vault.client
    SPOOL_CLOCK                        = var.clock
    SPOOL_BUILD                        = local.revision
    AzureWebJobsStorage__accountName   = module.vault.account
    AzureWebJobsStorage__credential    = "managedidentity"
    PYTHON_ISOLATE_WORKER_DEPENDENCIES = "1"
  }
  depends_on = [module.vault]
}
resource "azurerm_role_assignment" "host" {
  scope                            = module.vault.scope
  principal_id                     = azurerm_function_app_flex_consumption.desk.identity[0].principal_id
  role_definition_name             = "Storage Blob Data Owner"
  skip_service_principal_aad_check = true
}
resource "terraform_data" "publish" {
  triggers_replace = [local.revision, var.clock, azurerm_function_app_flex_consumption.desk.id, filesha256("send.py")]
  depends_on       = [azurerm_role_assignment.host]
  provisioner "local-exec" {
    command = "python send.py"
    environment = {
      SPOOL_SITE   = local.app
      SPOOL_GROUP  = var.group
      SPOOL_SUB    = var.subscription
      SPOOL_TENANT = var.tenant
      SPOOL_FILES  = jsonencode(local.files)
      SPOOL_BUILD  = local.revision
    }
  }
}
output "endpoint" {
  value = "https://${azurerm_function_app_flex_consumption.desk.default_hostname}"
}
