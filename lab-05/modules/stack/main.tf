locals {
  prefix       = "catshop-${var.env}"
  db_host      = "${local.prefix}-db"
  database_url = "postgresql://catshop:${var.db_password}@${local.db_host}:5432/catshop"
  digest       = split("@", var.image)[1]
  admin_pw     = "/run/secrets/admin_password"
  app_pw       = "/run/secrets/app_password"
}

resource "docker_network" "env" {
  name     = local.prefix
  internal = true
}

resource "docker_volume" "pgdata" {
  name = "${local.prefix}-pgdata"
}

resource "random_password" "admin" {
  length  = 24
  special = false
}

resource "docker_image" "postgres" {
  name         = "postgres:16-alpine"
  keep_locally = true
}

resource "docker_image" "nginx" {
  name         = "nginx:1.27-alpine"
  keep_locally = true
}

resource "docker_image" "app" {
  name         = var.image
  keep_locally = true
}

resource "docker_container" "db" {
  name         = local.db_host
  image        = docker_image.postgres.image_id
  restart      = "unless-stopped"
  wait         = true
  wait_timeout = 120

  env = [
    "POSTGRES_PASSWORD_FILE=${local.admin_pw}",
  ]

  entrypoint = ["/usr/local/bin/db-start.sh"]

  upload {
    file       = "/usr/local/bin/db-start.sh"
    content    = file("${path.module}/db-start.sh")
    executable = true
  }

  upload {
    file    = local.admin_pw
    content = random_password.admin.result
  }

  upload {
    file    = local.app_pw
    content = var.db_password
  }

  volumes {
    volume_name    = docker_volume.pgdata.name
    container_path = "/var/lib/postgresql/data"
  }

  healthcheck {
    test     = ["CMD-SHELL", "psql \"postgresql://catshop:$(cat /run/secrets/app_password)@127.0.0.1/catshop\" -tAc 'select 1'"]
    interval = "2s"
    timeout  = "3s"
    retries  = 30
  }

  networks_advanced {
    name = docker_network.env.name
  }
}

resource "docker_container" "app" {
  count   = var.replicas
  name    = "${local.prefix}-app-${count.index}"
  image   = docker_image.app.image_id
  restart = "unless-stopped"

  env = [
    "APP_ENV=${var.env}",
    "INSTANCE_ID=${var.env}-${count.index}",
    "LOG_LEVEL=${var.log_level}",
    "CAT_GREETING=${var.cat_greeting}",
    "CATS_PER_PAGE=${var.cats_per_page}",
    "APP_SECRET=${var.app_secret}",
    "DATABASE_URL=${local.database_url}",
    "IMAGE_DIGEST=${local.digest}",
  ]

  networks_advanced {
    name = docker_network.env.name
  }

  depends_on = [docker_container.db]
}

resource "docker_container" "proxy" {
  name    = "${local.prefix}-proxy"
  image   = docker_image.nginx.image_id
  restart = "unless-stopped"

  upload {
    file = "/etc/nginx/conf.d/default.conf"
    content = templatefile("${path.module}/nginx.conf.tftpl", {
      hosts = docker_container.app[*].name
    })
  }

  networks_advanced {
    name = docker_network.env.name
  }

  networks_advanced {
    name = var.edge_network
  }

  lifecycle {
    replace_triggered_by = [docker_container.app]
  }
}
