---
title: "ArchiveBox"
---

Homepage: <https://archivebox.io/>

ArchiveBox saves web pages you give it as HTML, PDF, screenshots, WARC and media, so you keep a copy after the original goes away.

## Usage

Set `archivebox_enabled: true` in your `inventories/<your_inventory>/nas.yml` file.

The ArchiveBox web interface can be found at <http://ansible_nas_host_or_ip:8001>.

## Specific Configuration

An admin user is created on first start with `archivebox_admin_username` and `archivebox_admin_password` (default `admin` / `archivebox-pass`). Set the password from [Ansible Vault](../../further-configuration/ansible-vault.md) before enabling. Changing these variables later doesn't change the existing user; use the web UI for that.

By default only logged-in users can see or add archives. Set `archivebox_public_index`, `archivebox_public_snapshots` or `archivebox_public_add_view` to `true` to open those up.

Archives are stored in `archivebox_data_directory` (default `{{ docker_home }}/archivebox`). They can grow large, so point it at your storage pool if `docker_home` is on a small disk.

To run ArchiveBox CLI commands, for example to import a bookmarks file:

```bash
docker exec -i --user=archivebox archivebox archivebox add < bookmarks.html
```
