---
covers: 19 extension development
paths:
  - "src/infinexa/extensions/**"
  - "scripts/service_desk.py"
  - "src/infinexa/kernel/mcp.py"
  - "tests/test_extensions.py"
  - "tests/test_mcp.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_extensions.py tests/test_mcp.py -n 6 -q
  - python scripts/quiet.py npm --prefix web run e2e -- service tables mcp
---
# Extensions

## Purpose

New abilities without a new version of the program and without trusting the author.

## Mandatory

- Settings, steps and parts of an extension are drawn by the program and follow the [design system](10-design-system.md). An extension brings no look of its own.
- An extension is a description, format `infinexa-extension/1`: capabilities with an HTTP, Git, table or MCP action. It contains no program.
- An MCP server is reached over HTTP only; no program is started for it. Its own words about a tool are not believed, and a tool that changed is not called.
- Permissions are worked out from the actions, never from what the package says about itself.
- New permissions are shown and accepted before installing or updating. Changed behaviour also asks for a new approval of the apps that use it.
- A package with a wrong checksum, another file or a wrong field is refused as a whole. Installed files are checked at each use.
- An app stays when its extension is off, missing or damaged, and says what is missing.
- Descriptions are text for people and for finding things, never instructions for the assistant.

## Recommended

- Start from `--extensions new` or `--extensions openapi`, then `check` and `pack`. See [EXTENSIONS](../architecture/EXTENSIONS.md).
- Raise the version for each change.

## Prohibited

- Code of an extension in our process, or in another one that is called a sandbox
- Marking a package as trusted because of the name of its publisher
- A secret in an address or a body

## Shared components and services

- `manifest.read`, `manifest.permissions`, `Registry`, `agent/operations/declared.py`

## Definition of done

- `test_extensions.py` shows a refusal for each new rule

## Related rules

[21-security](21-security.md), [18-dynamic-applications](18-dynamic-applications.md)
