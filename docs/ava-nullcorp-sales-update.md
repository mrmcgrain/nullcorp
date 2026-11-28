# Ava's NullCorp sales brief

Status: prepared, not applied to the running agent.

Target number: (480) 672-9219, E.164 +14806729219.

The number-to-tenant mapping and currently active prompt have not yet been read from production. Administrator sign-in is required before selecting or editing the target record.

## Prepared configuration

Assistant name: Ava

Greeting:

> Thanks for calling NullCorp. I'm Ava, our AI receptionist. What would you like to make easier in your business?

Instructions: [ava-nullcorp-sales-prompt.txt](ava-nullcorp-sales-prompt.txt).

The brief covers all NullCorp services, the technology-should-adapt-to-humanity principle, the make-or-save-money business goal, forward-deployed engineering, discovery and lead capture, and consultation, quote and project-brief follow-up. Ava also demonstrates and sells voice agents like herself. It retains honest AI identity and tool-confirmed outcome rules.

## Verified configuration mechanism

The deployed recovery source in /mnt/dev/23/vps-receptionist-docker/persistence/postgres.js resolves the called E.164 number through phone_numbers to its tenant, requires exactly one active receptionist_configs record, and composes config.instructions with platform call-control instructions and that tenant's business profile. New calls receive this assembled configuration. The application also supports a file-based default, so the actual runtime mode must be confirmed before applying a change.

The local docs/SALES-RECEPTIONIST-PROMPT.txt in the development checkout is an older Frontdesk sales document using the name Alex. It has not been established as this number's active prompt and was not changed.

## Access and remaining work

SSH as mmcgrain works, but the account has no Docker access, cannot read the root-owned runtime configuration, and sudo requires authentication. Existing saved administrator and workspace credentials were rejected by the app. No password or access configuration was changed.

1. Sign in to https://receptionist.nullcorp.dev/admin/ with a working platform administrator account.
2. Find +14806729219 and confirm its tenant and single active receptionist.
3. Preserve the current greeting, instructions and relevant business-profile fields before editing.
4. Apply the prepared Ava greeting and instructions only to this tenant, aligning the business profile with the supplied NullCorp company information while preserving voice, routing, booking and unrelated settings.
5. Read back the saved configuration and verify its runtime assembly. A real phone-call acceptance check remains separate from configuration readback.

No live prompt, database, phone route, provider setting, model, credential, or running application was changed during this preparation.
