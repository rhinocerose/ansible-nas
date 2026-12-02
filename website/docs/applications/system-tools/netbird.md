---
title: "NetBird"
---

Homepage: <https://netbird.io/>

NetBird is a self-hosted, WireGuard-based VPN and zero-trust network access platform. It connects machines, containers and networks through an overlay network without opening ports on each peer.

## Usage

Set `netbird_enabled: true` in your `inventories/<your_inventory>/nas.yml` file.

The NetBird dashboard can be found at <http://ansible_nas_host_or_ip:8085>.

## Specific Configuration

NetBird requires clients to reach the management server at a URL that is resolvable from every peer. To use the dashboard and management API on the same origin, set `netbird_available_externally: true`, create a DNS record for `netbird.<your-domain>` and forward ports `80` and `443` to Ansible-NAS. Traefik then serves the dashboard, API, WebSocket and gRPC endpoints on that hostname.

Port `3478/udp` is used for STUN and must be reachable by peers. The management server listens on `8086` and the dashboard on `8085` for local access, but these ports are not a substitute for a properly published URL when remote peers are involved.

### Secrets

The role ships public placeholder values for `netbird_relay_auth_secret`, `netbird_datastore_encryption_key` and `netbird_session_cookie_encryption_key`, and the preflight check refuses to deploy the server until all three are changed. Generate each with `openssl rand -base64 32` and keep them in your vault. The encryption keys must remain unchanged after the data directory has been initialised.

### Making the NAS a peer

`netbird_enabled` only runs the control plane. To reach the NAS from other NetBird peers, also set `netbird_client_enabled: true`. This runs the `netbirdio/netbird` client with host networking, so peers reach each service on its normal port over the `wt0` interface.

1. In the dashboard, create a one-off setup key with a short expiry (Setup Keys).
2. Put it in `netbird_client_setup_key` (via your vault).
3. If the control plane is not on this NAS (a VPS, or NetBird Cloud at `https://api.netbird.io`), set `netbird_client_management_url` to it. The client can then be used with `netbird_enabled: false`.

The key is only used for the first enrolment; the peer identity is kept in `netbird_client_data_directory`. Use the dashboard's Access Control policies to limit which peers can reach the NAS, and keep the client on the same version as the server.

### Image versions

All three images are pinned by digest (the matching tag is in a comment in the role defaults). Set `netbird_*_image_version` to a tag such as `latest` to follow upstream instead.

After the containers have started, open the dashboard URL and complete the setup page to create the first administrator account.
