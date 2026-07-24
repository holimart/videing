# Unity Personal license for the Docker renderer

This project renders Unity 6 inside Docker because the Ubuntu 20.04 host cannot run that Editor natively. Unity Personal must be activated **inside the container environment**; the host Hub activation alone is not enough.

## One-time setup that was verified here

1. Install Unity Hub and sign in.
2. In Hub open **Licenses** → **Add license** → **Get a free personal license** and accept the terms.
3. Build the helper image:

```bash
docker build -t videing/unity-cli-auth:6000.3.20f1 -f docker/Dockerfile.unity-cli-auth .
```

4. Install Unity CLI into the private external cache if it is absent. Its executable must remain outside the repository at `$UNITY_CACHE_ROOT/unity-cli-home/.unity/bin/unity`.
5. Run `unity auth login --non-interactive --no-banner` inside the helper, open the one-time URL it prints, and complete browser sign-in.
6. Run `unity license activate --personal --accept-eula --non-interactive --no-banner` in the same private helper home. Confirm with `unity license status`.

## This host’s Linux desktop-keyring requirement

Unity CLI stores its browser token in the desktop secret service. Docker’s default AppArmor policy blocks that service. For the **short-lived auth/activate helper only**, run it with all of the following:

```bash
--security-opt apparmor=unconfined \
--user "$(id -u):$(id -g)" \
-e XDG_RUNTIME_DIR="/run/user/$(id -u)" \
-e DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus" \
-v /run/user/"$(id -u)"/bus:/run/user/"$(id -u)"/bus \
-v /etc/passwd:/etc/passwd:ro
```

Do **not** use `apparmor=unconfined` for normal render runs. The renderer only mounts the resulting private home at `$UNITY_CACHE_ROOT/unity-cli-root-home` and runs under the normal Docker policy.

## Security and handoff rules

- Never commit, copy, archive, or share `$UNITY_CACHE_ROOT/unity-cli-root-home`; it contains account-linked license state.
- Never put a Unity username, password, serial, `.ulf`, `.alf`, or browser URL in `.env`, shell history, repository files, or logs intended for sharing.
- Unity Personal uses the browser-account route above. Manual `.alf`/`.ulf` activation is for paid serial-license workflows, not Personal.
- If the entitlement is returned or expires, repeat only steps 5–6. Rendering can continue afterward with `docker/render-spider-king.sh`.

Official references: [Unity Hub license management](https://docs.unity.com/en-us/hub/manage-license), [Unity CLI](https://docs.unity.com/en-us/unity-cli/use-unity-cli).
