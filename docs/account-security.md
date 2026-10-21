# Account security and rollout

This milestone adds email ownership proofs, password recovery and change,
optional fingerprint unlock, rolling sessions, and a reversible Android build
policy. All schema-dependent behavior is opt-in. Pushing `experimental` may
deploy the API, so the defaults continue to work against the existing schema.
No migrations run during API startup or Railway pre-deployment.

## Account behavior

New clients use `GET /api/v1/auth/capabilities`. When email is available,
registration uses `/registration/start` followed by `/registration/finish`.
Only successful proof creates the account and issues a session. Pending records
contain an Argon2id password hash, never a plaintext password. Repeated request
identifiers do not send again; a changed pending password is compared using
Argon2 rather than retaining a fast password verifier.

Recovery uses `/recovery/start` and `/recovery/finish`. A successful reset never
signs the user in automatically. It revokes every session for that account and
invalidates outstanding ownership codes. Changing a password requires the current
password and has the same revocation effect. New passwords contain **8–128 Unicode
code points**; login continues accepting existing passwords of 1–128 characters.
Argon2id remains the password hasher. Passwords are not trimmed or stored by Flutter.

Established accounts retain normal password access. Missing verification metadata
means “not verified”, never “cannot log in”. Settings offers ownership verification
without forcing it. Accounts without current email access can keep using their
existing password; recovery still requires control of the email. Email changes
and manual identity recovery are outside this milestone.

Every accepted registration/recovery request sends the same neutral code email,
including duplicate registration and unknown recovery addresses. Responses,
provider calls and quotas therefore do not reveal account existence. Unknown
recovery completion returns the same empty success response without creating an
account. Duplicate registration cannot overwrite an account; after proving email
ownership, the user is directed to sign in or reset. Legacy `/register` keeps its
old contract until `REGISTRATION_VERIFICATION_REQUIRED=true`; that flag disables
the direct registration route, including when email delivery is unavailable.

## Email and abuse controls

The runtime calls `https://api.resend.com/emails` directly using a **sending-only**
key restricted to `craveverify.dev`. The ChatGPT Resend connector is used only for
account inspection and delivery confirmation. It is not part of the API runtime.
Use `CraveWise <verify@craveverify.dev>`; receiving is disabled, so this address is
not presented as a support inbox. Emails include HTML and plain text, an expiry,
and instructions to ignore unsolicited requests. No password or code is put in
the subject. Tracking is disabled on the verified domain.

Observed Resend allowance on 21 October 2026: **100/day, 3,000/month and 10 API
requests/second**. Other senders on the same workspace also consume its allowance.

| Control | Default |
| --- | --- |
| Code | 8 random decimal digits, HMAC with separate secret, 10 minutes, single use |
| Per address | 120 seconds between sends; 3 in a rolling hour; 5 in rolling 24 hours |
| Shared IP | 10 in a rolling hour; 20 in rolling 24 hours; IPv6 grouped by /64 |
| Global | 40 reserved sends per UTC day across all purposes and instances |
| Invalid codes | 5 total recent failures per address or 5 for one code; then 1-hour cooldown |
| Excessive send requests | 5 rejected requests within the tracked hour cause a 1-hour address cooldown |
| Failed logins | Persistent address counter; 10 failures then 15-minute cooldown |

Existing per-client/global ingress and concurrent-auth limits remain in place.
The persistent login limiter is enabled with `AUTH_SECURITY_ENABLED`; the existing
per-worker limiter still applies before it. Code/send cooldowns do not revoke
sessions or lock password login. A shared IP can exhaust its email allowance;
that is an intentional conservative free-tier tradeoff, configurable for a trusted
larger group. Distributed abuse can exhaust the global allowance; this protects
cost at the expense of email availability.

PostgreSQL serializes quota admission with one short-lived row lock. A reservation
and challenge commit **before** delivery. No network call holds that lock.
Provider failure, timeout or process death retains the reservation. HTTP delivery
has an 8-second timeout, blocks redirects, and makes one attempt without automatic
retries. Its stable Resend idempotency key lasts for the provider's documented
24-hour window; the application independently prevents resending an accepted
request identifier while its event is retained. A new explicit request after the
cooldown creates a fresh code and invalidates the previous code for that purpose.
Limits return `429` and `Retry-After`. Delivery-disabled/missing-key cases return a
generic `503` before creating a reservation. An ambiguous provider result has the
same generic accepted response; the user can explicitly retry after the cooldown.
Codes, token contents, addresses, provider bodies and secrets are not logged.

New email challenges retain email/pending-name data for at most the two-day
operational retention target; quotas store HMAC address/IP keys. Accepted requests
prune older rows. **Schedule `backend/ops/account_security_maintenance.sql` daily**
under the restricted API role to enforce retention during idle periods, clear
expired pending password hashes and remove expired sessions/replay history.
It is deliberately not wired into the price job or startup. Without that schedule,
idle records persist until the next accepted request or manual cleanup; do not
claim an automatic database TTL. Ordinary account data is unchanged.

## Sessions and fingerprint unlock

Access tokens last 15 minutes. With security enabled, refresh rotates the opaque
token, extends inactivity by 30 days and caps the session at 90 days from creation.
Both periods are configurable. The effective deadline is always the earlier one.
Legacy sessions keep working and adopt an absolute deadline at their first secure
refresh. Tokens are stored only as SHA-256 hashes on the server. A used refresh
token revokes its session family if replayed, including concurrently; other devices
are unaffected unless the password is reset/changed. Five active sessions per
account remain the maximum. Account-first lock ordering prevents an old-password
login racing recovery into a fresh authorized session. Logout also revokes a
family when presented with its retired refresh token.

Flutter shares one refresh operation across concurrent account requests and retries
an expired access request once. Real expiry clears private state and explains why
login is needed. Catalog data remains cached; saved account preferences remain on
the server. Temporary network failures retain the saved session for retry.

Android's generic BiometricPrompt and Flutter local_auth select authenticator
strength, not fingerprint alone. This implementation therefore uses the deprecated
**fingerprint-specific FingerprintManager** API and an Android Keystore CryptoObject.
It offers no face, PIN or device-credential substitute. Missing hardware/enrollment,
key invalidation, cancellation, lockout and unsupported implementations fall back
to CraveWise password login. Devices that cannot perform that operation cannot
enable the feature. Physical device compatibility remains a required release check.

Opt-in requires an actual fingerprint operation. `/fingerprint/enroll` issues a
separate random 256-bit device login credential, stored only as a SHA-256 hash on
the server and RSA-OAEP ciphertext in the phone's fingerprint vault. The device
credential cannot be used as an access or refresh token. `/fingerprint/login`
checks it at the backend and creates an ordinary, separately revocable session.
Active session tokens stay in memory while fingerprint login is enabled; the
ordinary saved refresh-token copy is removed after successful opt-in. Settings
loads local fingerprint state independently of email capabilities/status outages.

**Explicit logout revokes the active session and preserves opted-in device login.**
The login screen offers Sign in with fingerprint. Cancellation leaves the user
signed out. Password fallback preserves the opt-in; successful password sign-in to
the same account renews its device credential using public-key encryption without
another fingerprint prompt. Signing in to another account removes the local
association instead of transferring it. Turning the Settings switch off revokes
this device credential and restores ordinary secure session storage. Removing the
saved account from the login screen deletes its local key/ciphertext; an
inaccessible server credential then expires normally. Resetting/changing the
password immediately revokes all account sessions and device credentials.

Device login has the same configurable **30-day rolling inactivity and 90-day
absolute lifetime**, with at most five saved device credentials per account.
The random device secret remains stable between password sign-ins; active refresh
tokens still rotate and have replay detection. The device secret is a bearer
credential, not a passkey or hardware attestation. Server-side expiry/revocation
always applies. Invalidated keys, expired credentials or unsupported hardware
require password sign-in and, where needed, a fresh opt-in.

This is **process-start quick login**, not a lock on every background/resume.
Private-key decryption requires a fresh fingerprint operation. The dialog cancels
on pause/destroy or after 30 seconds. Changing fingerprint enrollment invalidates
the key on API24+. Any fingerprint enrolled on the phone can unlock it; Android
does not disclose which finger/person matched. CraveWise never stores fingerprint
data or matches fingerprints against accounts. Android backup remains disabled.
A compromised/rooted OS is outside this convenience feature's threat boundary.

## Minimum Android build

`GET /api/v1/client-policy` returns a separate policy alongside the existing signed
GitHub `latest.json` update mechanism. Android sends `X-CraveWise-Platform: android`
and its native installed `X-CraveWise-Build`. Native lookup is bounded and cancelled
on disposal. When enforcement is enabled, old/missing builds receive `426` on
account routes. Capability discovery, policy, health and logout remain accessible;
public recipes/recommendations and the research study are not version locked.
Explicit non-Android platforms keep account access. Headers are trivially
spoofable: this is a compatibility control, **not authorization or attestation**.

A fresh client without reachable policy metadata continues normally; the server
still enforces its policy on account requests. A known server `426` keeps the
mandatory-update screen through an outage. A fresh policy disabling enforcement
clears it, including when a concurrent failed check races a `426`. The screen
reuses checksum/package/version/signing-certificate verification from the existing
updater. No unverified URL or alternate APK source is introduced. A fresh app
process rechecks policy; no permanent cached lock is written.

## Owner rollout and rollback

1. Review the PR and keep all new flags at their default `false`; leave
   `MINIMUM_ANDROID_BUILD=0`. A safe API deploy requires no new tables or secrets.
2. **Approve schema/grant changes separately.** Back up the live database, verify
   the target environment and current Alembic revision, and use a temporary owner
   connection outside Railway runtime. Run `alembic upgrade head` then apply
   `backend/ops/account_security_grants.sql`. The original runtime-role setup must
   already exist. Do not grant DDL or schema ownership to either runtime role.
   No production migration or new grant was executed for this milestone.
3. Configure Railway secrets `RESEND_API_KEY` and a separate stable random
   `AUTH_CODE_SECRET` of at least 32 characters. Do not reuse the database/signing
   key, commit `.env`, paste keys in chat, or place them in the APK. Create the key
   in Resend with Sending access and the single verified domain. Keep local and
   Railway settings distinct; a local `.env` entry does not configure Railway.
4. After schema/grants are verified, enable `AUTH_SECURITY_ENABLED=true` first;
   check login/refresh/logout using the restricted API role. Schedule daily
   maintenance. The price role must have no access to any security table.
5. After explicit owner approval for the Android release, ship the compatible
   **signed** client through the existing main/release workflow. Verify its
   increasing versionCode, source commit, SHA-256, package and signing certificate;
   install over the prior signed release on real devices and test fingerprint,
   cancellation/enrollment changes, restart, offline use and update installation.
   A debug APK compile does not prove any of those hardware/release checks.
6. Enable `EMAIL_DELIVERY_ENABLED=true` and verify approved-address delivery on
   Railway, then enable `REGISTRATION_VERIFICATION_REQUIRED=true` to close direct
   registration. Existing password logins stay available. Real email tests in this
   milestone used isolated local databases, not Neon or Railway.
7. Only after that signed release/update path is verified and the owner approves,
   set `MINIMUM_ANDROID_BUILD` to a published supported build and enable
   `MINIMUM_ANDROID_ENFORCED=true`. Never require a build newer than the signed
   release available in `latest.json`. Merging main automatically publishes Android;
   do not merge this PR without that separate release decision.

Emergency controls: set `EMAIL_DELIVERY_ENABLED=false` to stop new sends; already
delivered proofs can finish. Set `MINIMUM_ANDROID_ENFORCED=false` to remove the
version lock and use Retry access check. To revert schema-dependent behavior,
first disable `REGISTRATION_VERIFICATION_REQUIRED`, then email and security flags;
retain the added tables and grants. Disabling security temporarily restores the
legacy fixed-deadline/replay policy; re-enable after repair. Avoid destructive
downgrades; if absolutely required, disable flags, drain requests and obtain owner
approval before dropping security data. Rotate a compromised Resend key independently.
Password changes also fail closed while account security is disabled: legacy mode
cannot safely revoke device credentials in the optional schema. This prevents a
password changed during rollback from leaving an old device credential valid
when security is re-enabled. Ordinary password login remains available.
Rotating `AUTH_CODE_SECRET` invalidates pending codes and address/IP cooldown keys,
so disable email first, retain global reservations, and start new proofs afterward.

## Verification record

The first backend HTTPS smoke test sent two approved-address test emails.
Resend reported **2 sent, 2 delivered, 0 bounced, 0 failed**. Disposable registration
completed, an immediate extra send was blocked, recovery completed after the real
120-second cooldown, and the prior refresh token was rejected. No customer account
or production schema was used. Provider delivery is not a claim that a person read
the message. A third email completed owner-operated registration on the physical
phone against a separate local test database. Codes and recipient addresses are
omitted from repository artifacts.

Local PostgreSQL **18.6** ran the complete Alembic migration chain plus grants,
including concurrent same-request admission, one-send idempotency, global budgeting,
refresh replay revocation and restricted-role recovery. All **23** role/concurrency
checks initially passed; the final device-credential/grant suite passed **24**,
including login after logout and revocation on recovery. The WSL environment used
Python3.14 with auth dependencies only;
the pinned inference wheel is unavailable for it, so this is not an ML-environment
validation. The regular Windows backend environment and CI cover the project pins.

Flutter tests cover verified signup before token storage, recovery form validation,
fingerprint cancellation/password fallback/server revocation, transparent verification
refresh, metadata outages, concurrent `426`, policy rollback, preserved opt-in after
logout/same-account sign-in, account separation, and delayed email metadata.
Final local regression: **1,235 backend tests passed**, with 24 PostgreSQL checks
skipped on Windows and passed separately in WSL; **191 Flutter tests passed**,
Flutter analysis was clean, Ruff checked/formatted 233 Python files, and all **92
Android release safety checks** passed without publishing. The debug APK compiled.

The separate **CraveWise auth test** app ran on a Samsung SM-S928B with Android16
(API36), using an isolated loopback backend through USB ADB reverse. Its debug
package suffix prevents replacing the regular app. Debug cleartext is allowed
only for localhost/127.0.0.1; release network policy is unchanged. The owner
confirmed real email registration, fingerprint opt-in, setting persistence after
leaving/returning to Settings, logout, cancellation staying signed out, successful
fingerprint login after logout, and successful fingerprint login after a cold app
restart. The ordinary saved refresh-token entry was absent with opt-in enabled.
This is evidence for this phone only. Enrollment changes, other manufacturers,
and a signed-release upgrade/install remain separate release checks. GitHub CI,
release and Railway deployment outcomes are recorded after their actual runs.
The final rollback and delayed-response guards subsequently passed 22 focused
backend integration tests and 11 focused Flutter tests; full CI is recorded in
the follow-up PR.

The dependency audit also found a local `certifi` trust-store advisory. Its
minimum is now `2026.10.19`, and the local environment was patched. This is a CA
bundle update, not an inference/model upgrade. The optional research-only
`transformers==4.57.6` retains six previously recorded unique advisories; it is
absent from the API image, and its compatibility review remains due 27 October
2026 as documented in the earlier security milestone. Do not describe the entire
research environment as vulnerability-free.

## Sources

- [Android biometric authentication](https://developer.android.com/identity/sign-in/biometric-auth)
- [Flutter local_auth modality limitations](https://pub.dev/packages/local_auth)
- [Android fingerprint-specific implementation](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/java/android/hardware/fingerprint/FingerprintManager.java)
- [Android Keystore authentication parameters](https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec.Builder)
- [Resend HTTPS sending](https://resend.com/docs/api-reference/emails/send-email)
- [Resend idempotency](https://resend.com/docs/dashboard/emails/idempotency-keys)
- [Resend restricted API keys](https://resend.com/docs/dashboard/api-keys/introduction)
- [OWASP password recovery guidance](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [Certifi trust-store advisory](https://github.com/certifi/python-certifi/security/advisories/GHSA-6q48-6c7w-9gw2)
