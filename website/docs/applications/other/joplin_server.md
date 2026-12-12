---
title: "Joplin Server"
---

Homepage: <https://joplinapp.org/>

Joplin is an open source note-taking and to-do app. Joplin Server is its self-hosted sync target, so your notes sync between the desktop and mobile apps without a third-party cloud.

## Usage

Set `joplin_server_enabled: true` in your `inventories/<your_inventory>/nas.yml` file.

The Joplin Server web interface can be found at <http://ansible_nas_host_or_ip:22300>.

## Specific Configuration

Set `joplin_server_db_password`, ideally from [Ansible Vault](../../further-configuration/ansible-vault.md). Postgres only reads it when the database is first created.

`joplin_server_base_url` must match the address your clients use, or logins and sync fail. It defaults to `https://joplin.<your-domain>` when `joplin_server_available_externally` is true, and to `http://<nas-ip>:22300` otherwise.

The first login is `admin@localhost` / `admin`. Change both straight away under **Admin > Users**, and create a separate user for each person who syncs.

In each Joplin app, open **Synchronisation**, choose **Joplin Server** as the target and enter the base URL with your user's email and password.
