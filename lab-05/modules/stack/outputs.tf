locals {
  config_material = jsonencode({
    app_secret    = substr(sha256(var.app_secret), 0, 12)
    cat_greeting  = var.cat_greeting
    cats_per_page = var.cats_per_page
    database      = substr(sha256(local.database_url), 0, 12)
    log_level     = var.log_level
  })
}

output "config_fingerprint" {
  value = nonsensitive(substr(sha256(local.config_material), 0, 16))
}

output "copies" {
  value = docker_container.app[*].name
}
